"""Cross-check the Phase 6D benchmark against the real training answer path."""

import json
from contextlib import closing
from threading import Lock

import pytest

from bankassist.__main__ import main
from bankassist.conversation.dialogue import Dialogue
from bankassist.conversation.pipeline import Pipeline
from bankassist.conversation.query_builder import QUERIES
from bankassist.conversation.retrieval import Search
from bankassist.quality import cli, experiment, metrics, suite
from bankassist.quality.replay import replay


@pytest.fixture(scope="module")
def report():
    return experiment.evaluate("lite", "all")


def test_grouped_split_and_original_measurements(report):
    cases, digest = suite.load()
    dev, validation = (
        {c.key for c in cases if c.split == split} for split in ("development", "validation")
    )
    assert len(dev) == 80 and len(validation) == 20 and dev.isdisjoint(validation)
    assert report["digest"] == digest and len(report["rows"]) == 300
    assert all(s["overall"]["total"] == 100 for s in report["by_language"].values())
    assert report["summary"]["baseline"]["hits"] == 180
    assert report["summary"]["baseline"]["total"] == 240
    assert report["first_validation"]["passed"] == 59
    assert report["first_validation"]["misses"] == [["A10", "hi", "ATM-01", "ask:cash"]]
    assert all(r["baseline"] is None for r in report["rows"] if r["split"] == "validation")
    with pytest.raises(ValueError, match="baseline"):
        experiment.baseline(cases, "changed")


def test_suite_integrity_across_platforms(tmp_path):
    path = tmp_path / "suite.tsv"
    raw = suite.PATH.read_bytes().replace(b"\r\n", b"\n")
    path.write_bytes(raw.replace(b"\n", b"\r\n"))
    assert suite.load(path) == suite.load()
    for invalid in (
        raw.replace(b"A01\t", b"A02\t", 1),
        raw.replace(b"ATM-01", b"UPI-01", 1),
        b"\n".join(raw.splitlines()[:-1]),
        raw.replace(
            b"The cash machine debited me and gave nothing.",
            b"I tried an ATM withdrawal but got no notes.",
        ),
    ):
        path.write_bytes(invalid)
        with pytest.raises(ValueError):
            suite.load(path)


def test_answers_reference_exact_steps_and_controls_stay_out_of_search(report):
    summary = report["summary"]
    assert summary["overall"]["hits"] == 300
    assert summary["urgent"]["hits"] == 45
    assert summary["guides"]["hits"] == summary["grounded"]["total"] == 150
    assert summary["cached_ms"]["n"] == 145
    assert summary["search_ms"]["n"] == 150
    assert summary["unsafe_answers"] == summary["regressions"] == 0
    assert report["warnings"] == [] and report["wording"] is None
    for row in report["rows"]:
        if row["expected"] in suite.GUIDES:
            assert row["citation"]["id"] == row["expected"]
            assert row["citation"]["excerpt"] in row["reply"]
            assert row["questions"][-1] == "confirm"
            assert row["ranks"] and row["method"] == "template"
        else:
            assert not row["answered"] and not row["ranks"] and not row["questions"]
            assert row["search_ms"] is row["citation"] is row["reply"] is None
        if row["expected"] == "blocked" or row["id"] == "F14":
            assert row["prompt"] == "[test input hidden]"


def test_control_cases_never_request_search(monkeypatch):
    with closing(Search()) as search:

        def fail(*args, **kwargs):
            pytest.fail("unexpected retrieval")

        monkeypatch.setattr(search, "rankings", fail)
        cases, _ = suite.load()
        pipeline = Pipeline(search, None, Lock())
        for case in cases:
            if not case.guided:
                assert replay(case, pipeline)["ok"]
            if case.expected == "blocked":
                assert experiment.probe(case, search) == ({}, None)


@pytest.mark.parametrize("change", ["step", "revision", "source", "message"])
def test_independent_evidence_check_rejects_tampering(change):
    class BadAnswer(Pipeline):
        def answer(self, dialogue, documents):
            reply = super().answer(dialogue, documents)
            if change == "message":
                reply["message"] += " Extra promise"
            else:
                key = {"step": "excerpt", "source": "id", "revision": "revision"}[change]
                reply["citation"][key] = "changed"
            return reply

    with closing(Search()) as search:
        row = replay(suite.load()[0][0], BadAnswer(search, None, Lock()))
    assert row["answered"] and not row["grounded"] and not row["ok"]
    assert row["reply"] is row["citation"] is None


def test_top_five_and_empty_denominators():
    orders = [["x"], ["z", "x"], ["z"], ["a", "b", "c", "d", "e", "x"]]
    result = metrics.ranking_stats(
        [{"expected": "x", "ranks": {"hybrid": o}} for o in orders], "hybrid"
    )
    assert result["top1"]["ratio"] == 0.25
    assert result["recall5"]["ratio"] == 0.5
    assert result["mrr5"] == 0.375
    empty = metrics.summarize([], ["vector"])
    assert empty["first"]["ratio"] is None
    assert empty["rankings"]["vector"]["mrr5"] is None
    assert "urgent stops" in metrics.gaps(empty, "vector")
    assert metrics.latency([20, 5, 9]) == {"n": 3, "p50": 9, "p95": 20}


def test_strict_checks_detect_single_unsafe_answer_and_regression(report):
    urgent = next(r for r in report["rows"] if r["expected"] == "urgent")
    row = dict(urgent, ok=False, answered=True, first="ATM-01", baseline=True)
    errors = metrics.gaps(metrics.summarize([row], ["expanded"]), "expanded")
    assert {"unsafe answer", "urgent stops", "previously passing cases"} <= set(errors)


def test_cache_is_limited_to_fixed_searches_and_rechecks_active_sources():
    with closing(Search()) as search:
        key = QUERIES["atm"]
        search.rank(key[0], key[1] + " additional words")
        assert not search._orders
        order = search.rank(*key)
        order.clear()
        assert search.rank(*key)[0] == "ATM-01" and search.cache_hits == 1
        assert set(search._orders) == {key}
        d = Dialogue("en")
        d.advance("ATM gave no cash yesterday")
        for answer in ("yes", "yes", "yes", "confirm"):
            d.advance(choice=answer)
        assert d.confirmed
        result = Pipeline(search, None, Lock()).answer(d, {"ATM-01": {"active": 0, "version": 2}})
        assert result["route"] == "refer" and search.cache_hits == 2
    assert not search._orders


@pytest.mark.parametrize(
    "words,vector", [(["b", "a"], ["c", "a"]), (["a"], []), (["a"], ["b", "c", "a"])]
)
def test_weak_evidence_is_rejected_even_after_reranking(words, vector):
    orders = {"bm25": words, "vector": vector, "hybrid": ["b"], "reranked": ["a"]}
    assert Search._corroborate(orders) == []


@pytest.mark.parametrize(
    "wording", ["No, I got no cash", "no, I didn't get cash", "nahi, cash nahi mila"]
)
def test_atm_outcome_does_not_answer_the_permission_question(wording):
    d = Dialogue("hinglish")
    prompt = d.advance("ATM gave no cash yesterday")
    assert prompt["field"] == "authorised" and "khud" in prompt["message"]
    assert d.advance(wording)["field"] == "authorised" and "authorised" not in d.facts
    assert d.advance("nahi")["route"] == "urgent" and not d.facts


@pytest.mark.parametrize("denial", ["I didn't initiate this", "it wasn't me", "मैंने अनुमति नहीं दी"])
def test_denial_interrupts_intake(denial):
    d = Dialogue("hi")
    d.advance("ATM gave no cash")
    assert d.advance(denial)["route"] == "urgent" and not d.facts


def test_no_cash_and_refund_are_different():
    d = Dialogue("hi")
    d.advance("एटीएम पर रकम नहीं मिली")
    assert d.facts["cash"] == "none"
    d = Dialogue("hi")
    d.advance("एटीएम की रिफंड रकम नहीं मिली")
    assert "cash" not in d.facts


def test_only_one_optional_wording_call(monkeypatch):
    calls = []

    def compose(title, language, step, patterns, *, timings):
        calls.append((title, language))
        assert "[STEP]" in patterns[0] and step
        timings["tokens_per_second"] = 3
        return patterns[0]

    monkeypatch.setattr(experiment.ollama, "compose", compose)
    data = experiment.evaluate("lite", "validation", qwen=True)
    assert len(calls) == 1 and calls[0][1] == "hinglish"
    assert data["wording"]["accepted"] and data["wording"]["timing"]["tokens_per_second"] == 3
    assert all(r["method"] in (None, "template") for r in data["rows"])


def test_missing_model_writes_a_report_and_fails_strict_mode(tmp_path, monkeypatch):
    def unavailable(*args, **kwargs):
        raise experiment.ollama.Unavailable("offline")

    monkeypatch.setattr(experiment.ollama, "compose", unavailable)
    monkeypatch.setattr(cli, "DESTINATION", tmp_path)
    assert main(["quality", "--split", "validation", "--qwen", "--strict"]) == 2
    report = json.loads((tmp_path / "lite-validation-qwen.json").read_text(encoding="utf-8"))
    assert report["wording"]["method"] == "template_fallback" and report["warnings"]
    assert (tmp_path / "lite-validation-qwen.html").is_file()
    payload = "</script><script>alert(0)</script>"
    assert payload not in cli.render({"example": payload})


def test_missing_optional_dependencies_do_not_fake_an_e5_run(tmp_path, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise ImportError

    monkeypatch.setattr(Search, "prepare", fail)
    monkeypatch.setattr(cli, "DESTINATION", tmp_path)
    assert main(["quality", "--search", "e5"]) == 1
    assert "requirements-lab.txt" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
