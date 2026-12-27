"""Reopening an old comparison must be possible with no models, index or network."""

import json

import pytest

from bankassist import lab
from bankassist.__main__ import main
from bankassist.lab import ollama, qwen
from bankassist.lab.qwen_report import comparison


def forbidden(*args, **kwargs):
    pytest.fail("Unexpected network, model or index access")


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "_retrieve", forbidden)
    monkeypatch.setattr(ollama, "HTTPConnection", forbidden)


def make_report(tmp_path, monkeypatch, language):
    forms = {
        "atm-debited": "ATM-01",
        "upi-person": "UPI-01",
        "upi-shop": "UPI-02",
        "card": "CARD-02",
        "kyc": "KYC-01",
    }
    keys = iter(forms.values())

    def lookup(_):
        return {"status": "synthetic_only", "rankings": {"hybrid": [next(keys)]}}

    with monkeypatch.context() as patch:
        patch.setattr(ollama, "compose", lambda title, language, step, patterns: patterns[0])
        assert qwen.evaluate(language, lookup, tmp_path) == 0
    monkeypatch.setattr(ollama, "compose", forbidden)
    return tmp_path / f"qwen-{language}.json"


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
def test_reopen_preserves_inputs_and_runs_without_ollama(tmp_path, monkeypatch, language):
    path = make_report(tmp_path, monkeypatch, language)
    before = path.read_bytes()
    path.with_suffix(".html").write_bytes(b"an older page still in use")
    assert main(["lab", "feedback", "--language", language]) == 0
    assert path.read_bytes() == before
    assert path.with_suffix(".html").read_bytes() == b"an older page still in use"
    page = (tmp_path / f"qwen-feedback-{language}.html").read_bytes()
    assert page == comparison(json.loads(before))
    assert b"bankassist-training-feedback-v1" in page
    assert b"/*REPORT*/" not in page


@pytest.mark.parametrize(
    "name,value",
    [
        ("model_ms", -1),
        ("model_ms", True),
        ("synthetic_only", False),
        ("language", "hi"),
        ("human_review_required", False),
        ("qwen_status", "fallback"),
        ("reason", "unrelated"),
        ("case", "kyc"),
        ("draft", "arbitrary reply"),
        ("source", "wrong source"),
        ("baseline", "unexpected text"),
        ("extra", "not an approved field"),
    ],
)
def test_invalid_guide_does_not_replace_a_page(tmp_path, monkeypatch, name, value):
    path = make_report(tmp_path, monkeypatch, "en")
    target = tmp_path / "qwen-feedback-en.html"
    target.write_bytes(b"earlier report")
    report = json.loads(path.read_bytes())
    report["rows"][5][name] = value
    path.write_text(json.dumps(report), encoding="utf-8")
    assert main(["lab", "feedback"]) == 1
    assert target.read_bytes() == b"earlier report"


def test_invalid_input_and_missing_file_fail_closed(tmp_path, monkeypatch, capsys):
    assert main(["lab", "feedback"]) == 1
    assert "lab evaluate-qwen" in capsys.readouterr().err
    path = make_report(tmp_path, monkeypatch, "en")
    report = json.loads(path.read_bytes())
    report["rows"][0]["route"] = "urgent"
    for payload in [
        b"[]",
        b"{",
        b"x" * 65537,
        b"\xff",
        json.dumps(report).encode(),
        json.dumps({**report, "rows": []}).encode(),
    ]:
        path.write_bytes(payload)
        assert main(["lab", "feedback"]) == 1
        assert not (tmp_path / "qwen-feedback-en.html").exists()
