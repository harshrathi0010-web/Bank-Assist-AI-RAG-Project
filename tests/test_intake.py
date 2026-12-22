"""Offline Phase 3B tests. Neither real bank materials nor model weights are needed."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from bankassist.__main__ import main
from bankassist.lab import draft, evidence, intake, intake_eval, wording

ATM = intake.Intake(
    issue="atm", language="hinglish", authorised="yes", debit="yes", incident="2026-12-15"
)
RECORD = evidence.HANDBOOK[0]


def blocked(*args, **kwargs):
    pytest.fail("Unexpected model or search call")


def hit(key):
    return {"status": "synthetic_only", "rankings": {"hybrid": [key]}}


def retrieve_atm(query):
    assert query == "ATM se paise nahi nikle"
    return hit("ATM-01")


def test_priority_without_dependencies_or_well_formed_incident(monkeypatch, capsys):
    monkeypatch.setattr("bankassist.lab._retrieve", blocked)
    monkeypatch.setattr(wording, "choose", blocked)
    for args, expected, follow_up in [
        (["atm", "--urgent"], "manual", "atm"),
        (["card", "--authorised", "no"], "unauthorised", "card"),
        (["kyc", "--also", "fraud"], "fraud_signal", "kyc"),
        (["fraud", "--also", "billing"], "fraud_signal", "billing"),
    ]:
        assert main(["lab", "intake", *args, "--incident", "bad", "--llm"]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["route"] == "urgent"
        notes = result["review"]
        assert notes["reason"] == expected and follow_up in notes["follow_up"]
        assert notes["wording"] == "fixed" and notes["evidence"] is None


@pytest.mark.parametrize(
    ("update", "missing"),
    [
        ({"authorised": "unknown"}, "authorised"),
        ({"debit": "unknown"}, "debit"),
        ({"incident": None}, "incident"),
        ({"incident": "not-a-date"}, "incident"),
        ({"incident": "2026-02-30"}, "incident"),
        ({"incident": "20261215"}, "incident"),
        ({"incident": "2027-01-01"}, "incident"),
        ({"issue": "upi"}, "recipient"),
        ({"issue": "upi", "recipient": "merchant"}, "outcome"),
    ],
)
def test_unknown_asks_one_question_before_search(update, missing):
    result = intake.assess(ATM.model_copy(update=update), blocked, blocked)
    assert result["route"] == "clarify" and result["draft"].count("?") == 1
    assert result["review"]["missing"] == missing and "not-a-date" not in json.dumps(result)


@pytest.mark.parametrize(
    "changes",
    [
        {"issue": "billing"},
        {"issue": "partial"},
        {"issue": "card"},
        {"debit": "no"},
        {"issue": "kyc"},
        {"recipient": "person"},
        {"issue": "upi", "recipient": "merchant", "outcome": "no-credit"},
        {"issue": "upi", "recipient": "person", "outcome": "pending"},
    ],
)
def test_uncovered_combinations_withhold_guidance(changes):
    report = intake.assess(ATM.model_copy(update=changes), blocked, blocked)
    assert report["route"] == "refer" and report["draft"] is None


@pytest.mark.parametrize(
    "changed",
    [
        {"bank": "other"},
        {"product": "upi"},
        {"audience": "admins"},
        {"scope": "unrelated"},
        {"authority": "unknown"},
        {"edition": "obsolete"},
        {"page": 2},
        {"row": 2},
        {"fingerprint": "changed"},
        {"decision": "candidate"},
        {"decision": "withdrawn"},
        {"start": date(2026, 12, 16)},
        {"end": date(2026, 12, 20)},
    ],
)
def test_ineligible_rows_cannot_reach_wording(changed):
    record = replace(RECORD, **changed)
    result = intake.assess(ATM, retrieve_atm, blocked, records=(record,))
    assert result["route"] == "refer" and result["draft"] is None
    assert result["review"]["evidence"] is None


def test_missing_conflict_and_changed_text_fail_closed(monkeypatch):
    for records in ((), (RECORD, RECORD), (RECORD, replace(RECORD, decision="withdrawn"))):
        assert intake.assess(ATM, retrieve_atm, blocked, records=records)["draft"] is None
    card = draft.BY_ID["ATM-01"]
    monkeypatch.setitem(draft.BY_ID, card.id, card.model_copy(update={"title": "changed"}))
    result = intake.assess(ATM, retrieve_atm, blocked)
    assert result["review"]["reason"] == "changed_evidence" and result["draft"] is None


def test_boundaries_and_locked_step_including_local_fallback():
    bounded = replace(RECORD, start=date(2026, 12, 15), end=evidence.SNAPSHOT)
    first = intake.assess(ATM, retrieve_atm, records=(bounded,))
    assert first["synthetic_only"] and first["human_review_required"]
    assert first["review"]["evidence"]["handbook"]["row"] == 1
    assert intake.assess(ATM, retrieve_atm, lambda *_: "invented")["draft"] == first["draft"]
    assert intake.assess(ATM, lambda _: hit("S1"), blocked)["draft"] is None
    assert intake.assess(ATM, lambda _: hit("UPI-01"), blocked)["draft"] is None


def test_intake_forbids_free_form_case_fields():
    with pytest.raises(ValidationError):
        intake.Intake(issue="atm", notes="unstructured")
    with pytest.raises(ValidationError):
        intake.Intake(issue="atm", debit="probably")


def test_development_manifest_and_metrics_cannot_hide_wrong_hits():
    wrong = intake_eval.evaluate_intake(lambda _: hit("KYC-01"))
    assert wrong["revision"] == "3542df80113583a910f8dec819363b8a7e0548c2056caad716f9cbc781078147"
    assert len(wrong["cases"]) == 54
    assert wrong["metrics"]["urgent"] == {"passed": 12, "total": 12}
    for metric in ("top_topic", "cited_step"):
        assert wrong["metrics"][metric] == {"passed": 3, "total": 15}
    assert wrong["metrics"]["route"]["passed"] < 54


def test_handbook_references_and_step_text():
    content = (Path(__file__).resolve().parents[1] / "docs/demo-handbook.md").read_text(
        encoding="utf-8"
    )
    for row in evidence.HANDBOOK:
        section = content.split("## " + row.key + "\n", 1)[1].split("\n## ", 1)[0]
        assert f"Row {row.row}" in section and draft.RULES[row.key].step in section
