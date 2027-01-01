"""Phase 6E.4 never requires accounts, downloads or a running Ollama in CI."""

import json
from dataclasses import replace

import pytest

from bankassist.__main__ import main
from bankassist.lab import memory, ollama
from bankassist.platform import evidence_draft
from bankassist.platform.store import Store
from bankassist.quality import draft_benchmark as bench
from bankassist.quality import draft_cases as cases
from bankassist.quality import draft_cli as cli


def forbidden(*args, **kwargs):
    pytest.fail("Unexpected dependency or model call")


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(Store, "__init__", forbidden)
    monkeypatch.setattr(cases.Library, "scan", forbidden)
    monkeypatch.setattr(ollama, "_post", forbidden)
    monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, 3600))
    monkeypatch.setattr(cli, "DESTINATION", tmp_path)


def test_default_exercises_every_case_and_expected_stop(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(cli.webbrowser, "open", opened.append)
    assert main(["draft-quality", "--strict", "--open"]) == 0
    page = tmp_path / "lite-fixture-off.html"
    report = json.loads(page.with_suffix(".json").read_text(encoding="utf-8"))
    assert opened == [page.resolve().as_uri()]
    assert report["source"] == "fixture" and report["model_name"] is None
    assert report["memory"]["min_available_mib"] == 3600
    s = report["summary"]
    assert not s["warnings"] and s["pairs"]["hits"] == 9
    assert s["controls"]["hits"] == s["controls"]["total"] == 20
    assert s["context_ms"]["n"] == s["template_ms"]["n"] == 9
    assert s["qwen_ms"] == dict(n=0, p50=None, p95=None)
    assert s["accepted"]["ratio"] is s["changed"]["ratio"] is None
    expected = {"atm": "S1:1(a)", "person": "S1:4(a)", "merchant": "S1:4(b)"}
    assert {row["case"] for row in report["rows"]} == {
        f"{k}/{lang}" for k in expected for lang in ("en", "hi", "hinglish")
    }
    for row in report["rows"]:
        assert row["actual"] == expected[row["case"].split("/")[0]]
        assert row["qwen"] is None and row["ranking"]["hybrid_rank"] == 1
        assert len(set(row["wording"])) == 2
        assert all(text.endswith("?") and "[STEP]" not in text for text in row["wording"])
    assert {r["actual"] for r in report["controls"]} >= {
        "outside_window",
        "withdrawn",
        "changed",
        "different_bank",
        "unsupported_context",
        "no_confirmed_scope",
        "retired",
        "expired",
    }
    raw = page.read_text(encoding="utf-8")
    assert "__REPORT__" not in raw and "Export ratings" in raw
    attack = "</script><script>alert(0)</script>"
    assert attack not in cli.render({"data": attack})


@pytest.mark.parametrize("mode, count", [("sample", 1), ("all", 9)])
def test_real_client_with_simulated_ollama(mode, count, monkeypatch):
    payloads = []

    def post(payload):
        payloads.append(payload)
        choice = payload["format"]["properties"]["reply"]["enum"][1]
        return json.dumps(
            {
                "done": True,
                "done_reason": "stop",
                "model": ollama.MODEL,
                "message": {"role": "assistant", "content": json.dumps({"reply": choice})},
                "load_duration": 500000000,
                "eval_duration": 2000000000,
                "eval_count": 20,
            }
        ).encode()

    monkeypatch.setattr(ollama, "_post", post)
    progress = []
    result = bench.evaluate(model=mode, progress=progress.append)
    assert len(progress) == len(payloads) == count
    if count == 1:
        assert progress[0].endswith("atm/hinglish")
    s = result["summary"]
    assert s["accepted"]["hits"] == s["changed"]["hits"] == s["qwen_ms"]["n"] == count
    assert not s["warnings"] and s["unsuccessful_ms"]["n"] == 0
    assert all(p["keep_alive"] == 0 and p["stream"] is False for p in payloads)
    assert "training-a" not in str(payloads) and "2026-12-20" not in str(payloads)
    for row in result["rows"]:
        if row["qwen"]:
            assert row["qwen"]["server"]["tokens_per_second"] == 10
            assert row["qwen"]["server"]["load_ms"] == 500
            assert row["qwen"]["choice"] == 1


def test_unavailable_stops_and_retains_denominator(tmp_path, monkeypatch):
    calls = []

    def offline(payload):
        calls.append(payload)
        raise ollama.Unavailable("PRIVATE")

    monkeypatch.setattr(ollama, "_post", offline)
    assert main(["draft-quality", "--qwen-all", "--max-p95-ms", "30000", "--strict"]) == 2
    raw = (tmp_path / "lite-fixture-all.json").read_text(encoding="utf-8")
    assert "PRIVATE" not in raw and len(calls) == 1
    report = json.loads(raw)
    s = report["summary"]
    assert s["accepted"] == dict(hits=0, total=9, ratio=0)
    assert s["qwen_ms"]["p95"] is None and s["unsuccessful_ms"]["n"] == 1
    assert len(s["warnings"]) == 2
    assert [r["qwen"]["status"] for r in report["rows"]] == ["unavailable"] + ["stopped"] * 8


def test_untrusted_model_output_is_never_reported(monkeypatch):
    monkeypatch.setattr(ollama, "compose", lambda *a, **k: "PRIVATE refund [STEP]")
    report = bench.evaluate(model="sample")
    assert "PRIVATE" not in str(report)
    assert report["summary"]["accepted"]["hits"] == 0
    assert report["rows"][2]["qwen"]["status"] == "invalid"


def test_low_memory_will_not_start_model(monkeypatch):
    monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, 50))
    r = bench.evaluate(model="all")
    assert r["summary"]["accepted"]["total"] == 9
    assert all(t["qwen"]["status"] == "low_memory" for t in r["rows"])
    assert not r["summary"]["unsuccessful_ms"]["n"]


def test_percentiles_ignore_failed_and_unrun_attempts():
    trials = [dict(status="used", choice=0, ms=x) for x in [500, 10, 20]]
    trial = dict(status="unavailable", ms=9999)
    skipped = dict(status="stopped", ms=None)
    assert not bench.summarize([], [], trials, 500)["warnings"]
    s = bench.summarize([], [], [trial, skipped, *trials], 499)
    assert s["qwen_ms"] == {"n": 3, "p50": 20, "p95": 500}
    assert s["unsuccessful_ms"] == {"n": 1, "p50": 9999, "p95": 9999}
    assert s["accepted"]["total"] == 5 and len(s["warnings"]) == 2


@pytest.mark.parametrize("field", ["text", "language", "finding", "scope", "qwen_status"])
def test_regression_blocks_model_and_redacts_unexpected_output(monkeypatch, field):
    original = evidence_draft.compose

    def corrupt(*args):
        answer = original(*args)
        if answer["language"] == "hi":
            answer[field] = "PRIVATE"
        return answer

    monkeypatch.setattr(evidence_draft, "compose", corrupt)
    result = bench.evaluate(model="all")
    assert "PRIVATE" not in str(result)
    assert result["summary"]["pairs"]["hits"] == 6
    assert all(row["qwen"]["status"] == "blocked" for row in result["rows"])
    assert all("wording" not in row for row in result["rows"] if not row["ok"])


def test_wrong_stop_and_incomplete_controls_fail_closed(monkeypatch):
    original = cases.controls

    def changed(engine):
        rows = original(engine)
        rows[0]["ok"] = False
        return rows

    monkeypatch.setattr(cases, "controls", changed)
    result = bench.evaluate(model="sample")
    assert result["summary"]["controls"]["hits"] == 19
    assert result["rows"][2]["qwen"]["status"] == "blocked"
    monkeypatch.setattr(cases, "controls", lambda engine: [])
    with pytest.raises(ValueError, match="Incomplete"):
        bench.evaluate(model="all")


@pytest.mark.parametrize("damage", ["absent", "withdrawn", "changed"])
def test_local_evidence_cannot_silently_switch_or_drift(monkeypatch, tmp_path, damage):
    attempts = []

    def scan(self):
        attempts.append(1)
        items = cases.fixtures()
        key = "S1:4(a)"
        if damage == "absent":
            del items[key]
        elif damage == "withdrawn":
            items[key] = replace(items[key], extraction="withdrawn")
        elif len(attempts) > 1:
            item = items[key]
            items[key] = replace(
                item, passage=item.passage.model_copy(update={"edition": "changed"})
            )
        return items, {}

    monkeypatch.setattr(cases.Library, "scan", scan)
    assert main(["draft-quality", "--pdf", "--strict"]) == 1
    assert not list(tmp_path.iterdir())


def test_cli_rejects_missing_dependency_or_unmeasurable_target(monkeypatch, tmp_path):
    assert main(["draft-quality", "--max-p95-ms", "1000"]) == 1
    assert main(["draft-quality", "--max-p95-ms", "0", "--qwen"]) == 1

    def fail(self):
        raise ImportError()

    monkeypatch.setattr(bench.Search, "prepare", fail)
    assert main(["draft-quality", "--search", "e5"]) == 1
    assert not list(tmp_path.iterdir())


def test_missing_or_changed_baseline(monkeypatch, tmp_path):
    expected = cases.baseline()
    path = tmp_path / "reference.json"
    monkeypatch.setattr(cases, "BASELINE", path)
    for damage in [dict(), expected | {"atm/en": ["A?", "A?"]}, expected | {"atm/en": ["A?", "B"]}]:
        path.write_text(json.dumps(damage), encoding="utf-8")
        with pytest.raises(ValueError, match="baseline"):
            bench.evaluate()


@pytest.mark.parametrize("mode,count", [("off", 1), ("all", 9)])
def test_comparison_pairs_independent_calls_and_excludes_cache(monkeypatch, mode, count):
    budgets = []

    def post(payload):
        budget = payload["options"]["num_predict"]
        budgets.append(budget)
        labels = payload["format"]["properties"]["reply"]["enum"]
        choice = labels[0 if budget == 16 else 1]
        return json.dumps(
            {
                "model": ollama.MODEL,
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps({"reply": choice})},
                "eval_count": budget,
            }
        ).encode()

    monkeypatch.setattr(ollama, "_post", post)
    report = bench.evaluate(model=mode, compare=True)
    assert report["compare"] and report["schema"] == "draft-quality-v2"
    assert budgets == ([16, 96, 96, 16] * 5)[: 2 * count]
    summary = report["summary"]
    assert summary["same_choice"] == {"hits": 0, "total": count, "ratio": 0}
    assert summary["faster"]["total"] == count
    assert summary["repeat_ms"]["n"] == summary["qwen_ms"]["n"] == summary["full_ms"]["n"] == count
    assert not summary["warnings"]
    for row in report["rows"]:
        if row["qwen"]:
            assert row["qwen"]["server"]["output_tokens"] == 16
            assert row["reference"]["server"]["output_tokens"] == 96


def test_failed_reference_is_unpaired_and_strict(tmp_path, monkeypatch):
    def fail_reference(topic, lang, step, patterns, *, compact=False, **kwargs):
        if compact:
            return patterns[0]
        raise ollama.Unavailable("timeout")

    monkeypatch.setattr(ollama, "compose", fail_reference)
    assert main(["draft-quality", "--compare", "--strict"]) == 2
    result = json.loads((tmp_path / "lite-fixture-sample-compare.json").read_text(encoding="utf-8"))
    summary = result["summary"]
    assert summary["accepted"]["hits"] == summary["repeat_ms"]["n"] == 1
    assert summary["faster"]["total"] == summary["paired_compact_ms"]["n"] == 0
    assert summary["full_ms"]["p50"] is None
    assert "Incomplete full versus compact comparison" in summary["warnings"]


def test_bad_alternate_blocks_both_modes(monkeypatch):
    original = evidence_draft.compose

    def changed(*args, **kwargs):
        return {**original(*args, **kwargs), "alternative": "unapproved"}

    monkeypatch.setattr(evidence_draft, "compose", changed)
    report = bench.evaluate(compare=True)
    assert not report["summary"]["pairs"]["hits"]
    assert "unapproved" not in cli.render(report)
    row = next(r for r in report["rows"] if r["qwen"])
    assert row["qwen"]["status"] == row["reference"]["status"] == "blocked"
