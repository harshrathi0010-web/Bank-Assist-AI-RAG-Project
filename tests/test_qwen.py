"""Phase 5A uses synthetic lookups and an in-memory Ollama response in CI."""

import io
import json
from dataclasses import replace
from http.client import HTTPConnection

import pytest

from bankassist import lab
from bankassist.__main__ import main
from bankassist.desk.templates import URGENT, locked_step
from bankassist.lab import draft, evidence, intake, ollama, qwen
from bankassist.lab.qwen_report import comparison


def forbidden(*args, **kwargs):
    pytest.fail("Unexpected dependency call")


def hit(key):
    return {"status": "synthetic_only", "rankings": {"hybrid": [key]}}


def envelope(content='{"reply":"[STEP]"}', **overrides):
    return json.dumps(
        {
            "done": True,
            "done_reason": "stop",
            "model": "qwen2.5:3b",
            "message": {"role": "assistant", "content": content},
            **overrides,
        }
    ).encode()


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setattr(ollama, "HTTPConnection", forbidden)
    monkeypatch.setattr(lab, "_retrieve", forbidden)


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
@pytest.mark.parametrize(
    "case,key",
    [
        ("atm-debited", "ATM-01"),
        ("upi-person", "UPI-01"),
        ("upi-shop", "UPI-02"),
        ("card", "CARD-02"),
        ("kyc", "KYC-01"),
    ],
)
def test_grounded_drafts_and_baseline(monkeypatch, language, case, key):
    calls = []
    step = locked_step(key, language)

    def complete(payload):
        calls.append(payload)
        request = json.loads(payload["messages"][1]["content"])
        assert request == {
            "topic": draft.BY_ID[key].title,
            "language": language,
            "action_for_STEP": step,
            "schema": payload["format"],
        }
        assert payload["model"] == ollama.MODEL
        assert payload["stream"] is False and payload["keep_alive"] == 0
        assert payload["options"]["num_ctx"] == 1024
        assert payload["format"]["additionalProperties"] is False
        patterns = payload["format"]["properties"]["reply"]["enum"]
        assert len(patterns) == 3 and all(text.count("[STEP]") == 1 for text in patterns)
        return envelope(json.dumps({"reply": patterns[0]}, ensure_ascii=False))

    monkeypatch.setattr(ollama, "_post", complete)

    def retrieve(_):
        return hit(key)

    before = qwen.prepare(case, language, retrieve, baseline=True)
    assert not calls and before["qwen_status"] == "baseline"
    row = qwen.prepare(case, language, retrieve)
    assert len(calls) == 1 and row["qwen_status"] == "used"
    assert row["source"] == before["source"] == f"docs/demo-handbook.md#{key.lower()}"
    assert row["synthetic_only"] and row["human_review_required"]
    assert before["draft"] == row["baseline"] != row["draft"]
    assert row["draft"].endswith(step) and row["draft"].count(step) == 1
    assert "[STEP]" not in row["draft"] and row["model_ms"] >= 0


def test_stops_and_manual_override_never_touch_dependencies():
    assert set(qwen.FORMS) == set(draft.CASES)
    for language in ("en", "hi", "hinglish"):
        for case in qwen.FORMS:
            row = qwen.prepare(case, language, forbidden, urgent=True)
            assert row["route"] == "urgent" and row["draft"] == URGENT[language]
            assert row["qwen_status"] == "skipped" and row["source"] is None
        for case, route in [
            ("fraud", "urgent"),
            ("atm", "clarify"),
            ("upi", "clarify"),
            ("partial", "refer"),
            ("billing", "refer"),
        ]:
            row = qwen.prepare(case, language, forbidden)
            assert row["route"] == route and row["qwen_status"] == "skipped"
            assert row["model_ms"] is None and row["draft"] == row["baseline"]


def test_ineligible_or_withdrawn_evidence_cannot_reach_ollama(monkeypatch):
    def broken(_):
        raise RuntimeError("unavailable")

    for lookup in (broken, lambda _: hit("S9"), lambda _: hit("UPI-02")):
        row = qwen.prepare("atm-debited", "en", lookup)
        assert row["route"] == "refer" and row["draft"] is None and row["source"] is None

    original = qwen.assess
    records = tuple(replace(x, decision="withdrawn") for x in evidence.HANDBOOK)
    monkeypatch.setattr(qwen, "assess", lambda f, r: original(f, r, records=records))
    row = qwen.prepare("atm-debited", "en", lambda _: hit("ATM-01"))
    assert row["reason"] == "evidence_not_released" and row["draft"] is None


@pytest.mark.parametrize(
    "bad",
    [
        b"not JSON",
        b"\xff",
        b"[]",
        b"{" * 2000,
        envelope(done=False),
        envelope(done_reason="length"),
        envelope(done=1),
        envelope(model="a-different-model"),
        envelope(error="bad"),
        envelope(message={}),
        envelope(message={"role": "user", "content": "{}"}),
        envelope(
            message={"role": "assistant", "content": '{"reply":"[STEP]"}', "tool_calls": [{}]}
        ),
        envelope("null"),
        envelope('{"reply":"[STEP]","amount":500}'),
        envelope('{"reply":"secret injection","reply":"[STEP]"}'),
        envelope('{"reply":"[STEP] [STEP]"}'),
        envelope('{"reply":"[STEP] Refund tomorrow."}'),
        envelope('{"reply":"[STEP]\\u200b"}'),
        envelope('{"reply":"[STEP]","source":"fake"}'),
    ],
)
def test_invalid_output_never_echoed(monkeypatch, bad):
    monkeypatch.setattr(ollama, "_post", lambda payload: bad)
    row = qwen.prepare("kyc", "en", lambda _: hit("KYC-01"))
    assert row["qwen_status"] == "fallback"
    assert row["draft"] == row["baseline"] and row["draft"].endswith(draft.RULES["KYC-01"].step)
    assert "secret injection" not in json.dumps(row)
    assert "Refund" not in json.dumps(row)


def http_reply(raw, code=200, mime="application/json", length=None):
    size = len(raw) if length is None else length
    return (
        f"HTTP/1.1 {code} response\r\nContent-Type: {mime}\r\nContent-Length: {size}\r\n"
        "Connection: close\r\n\r\n"
    ).encode() + raw


@pytest.mark.parametrize(
    "reply,reason",
    [
        (http_reply(envelope()), None),
        (http_reply(b"", 302), "ollama_error"),
        (http_reply(b"", 404), "model_or_endpoint_missing"),
        (http_reply(b"", 503), "ollama_error"),
        (http_reply(envelope(), mime="text/html"), "invalid_response"),
        (http_reply(b"", length=ollama.MAX_BYTES + 1), "oversize_response"),
        (http_reply(envelope(), length=500), "incomplete_response"),
        (ConnectionRefusedError("hidden"), "ollama_unavailable"),
        (TimeoutError("hidden"), "timeout"),
    ],
)
def test_local_transport_and_exit_codes(monkeypatch, capsys, reply, reason):
    calls = []

    class Socket:
        def sendall(self, data):
            calls.append(data)

        def makefile(self, mode):
            return io.BytesIO(reply)

        def close(self):
            pass

    class Client(HTTPConnection):
        def connect(self):
            assert (self.host, self.port, self.timeout) == ("127.0.0.1", 11434, 45)
            if isinstance(reply, Exception):
                raise reply
            self.sock = Socket()

    monkeypatch.setattr(ollama, "HTTPConnection", Client)
    monkeypatch.setattr(lab, "_retrieve", lambda _: hit("ATM-01"))
    assert main(["lab", "qwen", "atm-debited"]) == int(reason is not None)
    text = capsys.readouterr().out
    row = json.loads(text)
    assert row.get("fallback_reason") == reason and "hidden" not in text
    assert row["qwen_status"] == ("fallback" if reason else "used")
    if calls:
        assert b"".join(calls).startswith(b"POST /api/chat HTTP/1.1")
        assert b"".join(calls).count(b"POST ") == 1


def test_cli_has_no_free_text_or_model_override(capsys):
    with pytest.raises(SystemExit):
        main(["lab", "qwen", "some customer message"])
    with pytest.raises(SystemExit):
        main(["lab", "qwen", "fraud", "--model", "other"])
    assert main(["lab", "qwen", "atm-debited", "--urgent"]) == 0
    assert json.loads(capsys.readouterr().out)["route"] == "urgent"


def test_comparison_only_after_all_controls_and_calls_pass(monkeypatch, tmp_path):
    def lookup(query):
        for topic, key in [
            ("atm", "ATM-01"),
            ("person", "UPI-01"),
            ("merchant", "UPI-02"),
            ("card", "CARD-02"),
            ("kyc", "KYC-01"),
        ]:
            if query in intake.PROMPTS[topic]:
                return hit(key)
        pytest.fail("Unexpected lookup")

    calls = []
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "_retrieve", lookup)

    def broken(payload):
        calls.append(payload)
        raise ollama.Unavailable("timeout")

    monkeypatch.setattr(ollama, "_post", broken)
    assert main(["lab", "evaluate-qwen"]) == 1
    assert len(calls) == 1 and not list(tmp_path.iterdir())
    monkeypatch.setattr(ollama, "_post", lambda payload: envelope())
    assert main(["lab", "evaluate-qwen", "--language", "hi"]) == 0
    report = json.loads((tmp_path / "qwen-hi.json").read_bytes())
    assert not report["quality_reviewed"] and len(report["rows"]) == 10
    assert sum(r["qwen_status"] == "used" for r in report["rows"]) == 5
    assert (tmp_path / "qwen-hi.html").read_bytes() == comparison(report)
    assert b"</script><img" not in comparison({"data": "</script><img>"})
