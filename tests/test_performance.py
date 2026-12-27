"""5B.2 contract tests. No server, optional packages, model downloads or PDF records."""

import ctypes
import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from bankassist import lab
from bankassist.__main__ import main
from bankassist.lab import intake, memory, ollama, qwen
from bankassist.lab.performance_report import dashboard

TOPICS = {
    "atm": "ATM-01",
    "person": "UPI-01",
    "merchant": "UPI-02",
    "card": "CARD-02",
    "kyc": "KYC-01",
}


def forbidden(*args, **kwargs):
    pytest.fail("Unexpected call")


@pytest.fixture
def fixture_run(monkeypatch, tmp_path):
    state = SimpleNamespace(events=[], payloads=[], available=4096, open=False)

    def lookup(query):
        for topic, key in TOPICS.items():
            if query in intake.PROMPTS[topic]:
                state.events.append(("query", topic))
                return {"status": "synthetic_only", "rankings": {"hybrid": [key]}}
        pytest.fail("Unexpected query")

    @contextmanager
    def experiment(*, rerank):
        assert not rerank and not state.open
        state.events.append("open")
        state.open = True
        try:
            yield SimpleNamespace(compare=lookup)
        finally:
            state.open = False
            state.events.append("closed")

    def post(payload):
        assert not state.open
        state.events.append("chat")
        state.payloads.append(payload)
        return json.dumps(
            {
                "model": ollama.MODEL,
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": '{"reply":"[STEP]"}'},
                "total_duration": 4_250_000_000,
                "load_duration": 2_000_000_000,
                "prompt_eval_duration": 250_000_000,
                "eval_duration": 2_000_000_000,
                "prompt_eval_count": 90,
                "eval_count": 10,
                "private": "do not store",
            }
        ).encode()

    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "_experiment", experiment)
    monkeypatch.setattr(ollama, "_post", post)
    monkeypatch.setattr(ollama, "HTTPConnection", forbidden)
    monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, state.available))
    return state


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
@pytest.mark.parametrize("reverse", [False, True])
def test_two_pass_benchmark(fixture_run, tmp_path, language, reverse):
    state = fixture_run
    args = ["lab", "benchmark-qwen", "--language", language]
    assert main(args + (["--reverse"] if reverse else [])) == 0
    base = tmp_path / ("performance-qwen-" + language + ("-reverse" if reverse else ""))
    data = base.with_suffix(".json").read_bytes()
    report = json.loads(data)
    assert base.with_suffix(".html").read_bytes() == dashboard(report)
    assert report["controls_passed"] == 5 and report["wording_changes"] == []
    assert report["order"] == (["shared", "separate"] if reverse else ["separate", "shared"])
    assert state.events.count("open") == state.events.count("closed") == 6
    assert state.events.count(("query", "atm")) == 2
    assert state.events[-6:] == ["chat"] * 6
    shared = ["15s", "15s", 0]
    assert [p["keep_alive"] for p in state.payloads] == (
        shared + [0] * 3 if reverse else [0] * 3 + shared
    )
    for a, b in zip(state.payloads[:3], state.payloads[3:], strict=True):
        assert {**a, "keep_alive": 0} == {**b, "keep_alive": 0}
    for group in report["passes"].values():
        assert group["retrieval"]["host"]["peak_used_mib"] == 4096
        assert group["model"]["reuse_blocked"] is None
        for call in group["model"]["calls"]:
            assert call["server"] == dict(
                total_ms=4250,
                load_ms=2000,
                prompt_eval_ms=250,
                eval_ms=2000,
                prompt_tokens=90,
                output_tokens=10,
                tokens_per_second=5,
            )
    assert b"do not store" not in data and b"messages" not in data and b"[STEP]" not in data
    assert b"demo-handbook" not in data
    assert not list(tmp_path.glob("qwen-*.json"))


def test_search_only_does_not_touch_ollama(fixture_run, tmp_path, monkeypatch):
    monkeypatch.setattr(ollama, "compose", forbidden)
    assert main(["lab", "benchmark-qwen", "--retrieval-only"]) == 0
    report = json.loads((tmp_path / "performance-retrieval-en.json").read_bytes())
    assert report["model"] is None
    assert all(list(p) == ["retrieval"] for p in report["passes"].values())
    assert fixture_run.events.count("open") == 6


def test_shared_evaluation_releases_and_supports_feedback(fixture_run, tmp_path, monkeypatch):
    before = tmp_path / "qwen-hi.json"
    before.write_bytes(b"older")
    assert main(["lab", "evaluate-qwen", "--reuse", "--language", "hi"]) == 0
    assert [p["keep_alive"] for p in fixture_run.payloads] == ["15s"] * 4 + [0]
    assert fixture_run.events.count("open") == 1
    report = json.loads((tmp_path / "qwen-reuse-hi.json").read_bytes())
    assert [r["qwen_status"] for r in report["rows"]] == ["skipped"] * 5 + ["used"] * 5
    monkeypatch.setattr(ollama, "compose", forbidden)
    monkeypatch.setattr(lab, "_experiment", forbidden)
    assert main(["lab", "feedback", "--reuse", "--language", "hi"]) == 0
    assert (tmp_path / "qwen-feedback-reuse-hi.html").is_file()
    assert before.read_bytes() == b"older"


@pytest.mark.parametrize(
    "scenario,expected",
    [("low", "low_starting_memory"), ("unavailable", "memory_unknown"), ("falls", "low_headroom")],
)
def test_avoid_retention_when_headroom_is_limited(
    fixture_run, monkeypatch, tmp_path, scenario, expected
):
    state = fixture_run
    if scenario == "unavailable":
        monkeypatch.setattr(memory, "read", lambda: None)
    elif scenario == "low":
        state.available = 2048
    else:
        post = ollama._post

        def pressured(payload):
            if payload["keep_alive"]:
                state.available = 512
            return post(payload)

        monkeypatch.setattr(ollama, "_post", pressured)
    assert main(["lab", "benchmark-qwen"]) == 0
    report = json.loads((tmp_path / "performance-qwen-en.json").read_bytes())
    assert report["passes"]["shared"]["model"]["reuse_blocked"] == expected
    assert [p["keep_alive"] for p in state.payloads[3:]] == (
        ["15s", 0, 0] if scenario == "falls" else [0] * 3
    )
    assert b"Reuse comparison incomplete" in (tmp_path / "performance-qwen-en.html").read_bytes()


@pytest.mark.parametrize("bad", [None, True, "12", -1, 3.4, 2**64])
def test_counter_failures_never_invent_zeros_or_break_drafting(bad):
    stats = ollama._timings({"eval_count": bad, "eval_duration": 0, "load_duration": bad})
    assert stats["load_ms"] is None and stats["output_tokens"] is None
    assert stats["tokens_per_second"] is None and stats["eval_ms"] == 0


def test_retrieval_must_match_before_model_work(fixture_run, tmp_path, monkeypatch):
    original = qwen.stage

    def altered(case, language, lookup):
        row, request = original(case, language, lookup)
        if fixture_run.events.count("open") == 6 and request:
            row["baseline"] = "changed"
        return row, request

    monkeypatch.setattr(qwen, "stage", altered)
    assert main(["lab", "benchmark-qwen"]) == 1
    assert not fixture_run.payloads and not list(tmp_path.iterdir())


def test_stops_on_failed_response_and_preserves_last_good_report(
    fixture_run, tmp_path, monkeypatch, capsys
):
    previous = tmp_path / "performance-qwen-en.html"
    previous.write_bytes(b"earlier")

    def fail(payload):
        fixture_run.payloads.append(payload)
        raise ollama.Unavailable("timeout")

    monkeypatch.setattr(ollama, "_post", fail)
    assert main(["lab", "benchmark-qwen", "--reverse"]) == 1
    assert "timeout" in capsys.readouterr().err
    assert len(fixture_run.payloads) == 1
    assert previous.read_bytes() == b"earlier" and not previous.with_suffix(".json").exists()


def test_windows_memory_layout(monkeypatch):
    def read(pointer):
        obj = pointer._obj
        assert obj.length == ctypes.sizeof(obj) == 64
        obj.total = 8192 * 2**20
        obj.available = 1024 * 2**20
        return 1

    kernel = SimpleNamespace(GlobalMemoryStatusEx=read)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=kernel), raising=False)
    assert memory._windows() == memory.Memory(8192, 1024)


def test_sampler_stops_on_interrupt_and_keeps_peak(monkeypatch):
    monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, 3072))
    with pytest.raises(KeyboardInterrupt), memory.Monitor() as monitor:
        monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, 1024))
        raise KeyboardInterrupt
    assert not monitor.worker.is_alive()
    assert monitor.summary()["peak_used_mib"] == 7168
