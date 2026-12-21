"""No network, ONNX or Qdrant required to verify the routing boundaries."""

import json

import pytest

from bankassist.__main__ import main
from bankassist.lab import draft, wording


def blocked(*args, **kwargs):
    pytest.fail("Unexpected retrieval or wording call")


def ranking(*keys, status="synthetic_only"):
    def retrieve(query):
        return {"status": status, "rankings": {"hybrid": list(keys)}}

    return retrieve


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [("fraud", "urgent"), ("atm", "clarify"), ("upi", "clarify"), ("partial", "refer")],
)
def test_early_routes_bypass_all_models(scenario, expected, monkeypatch, capsys):
    monkeypatch.setattr("bankassist.lab._retrieve", blocked)
    monkeypatch.setattr(wording, "choose", blocked)
    assert main(["lab", "draft", scenario, "--llm"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["route"] == expected and report["review"]["evidence"] is None
    if expected == "clarify":
        assert report["draft"].count("?") == 1
    if expected == "refer":
        assert report["draft"] is None


def test_manual_urgent_takes_priority_over_every_case():
    for name in draft.CASES:
        report = draft.review_case(name, blocked, blocked, urgent=True)
        assert report["route"] == "urgent"
        assert report["review"]["reason"] == "manual"
        assert report["review"]["reference"] == draft.SAFETY_SOURCE
        assert report["review"]["facts"] == list(draft.CASES[name].facts)
        assert "1930" in report["draft"] and "cybercrime.gov.in" in report["draft"]


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("atm-debited", "ATM-01"),
        ("upi-person", "UPI-01"),
        ("upi-shop", "UPI-02"),
        ("card", "CARD-02"),
        ("kyc", "KYC-01"),
    ],
)
def test_only_opening_changes_and_notes_are_separate(name, key):
    def select(title, openings):
        assert title == draft.BY_ID[key].title and openings == draft.OPENINGS
        return "B"

    plain = draft.review_case(name, ranking(key))
    styled = draft.review_case(name, ranking(key), select)
    assert plain["review"]["evidence"] == styled["review"]["evidence"]
    for result, opening in zip((plain, styled), draft.OPENINGS, strict=True):
        assert result["route"] == "guide"
        assert result["synthetic_only"] and result["human_review_required"]
        assert result["draft"] == opening + " " + draft.RULES[key].step
        evidence = result["review"]["evidence"]
        assert evidence["fixture"] == f"urn:bankassist:synthetic:{key}"
        assert evidence["rule"] == f"{draft.VERSION}/{key}"
        assert evidence["locked_step"] == draft.RULES[key].step
        assert key not in result["draft"]


def test_no_retrieval_fallback_to_second_place_or_unapproved_evidence():
    for case, retrieve in [
        ("billing", ranking("CARD-02", "CARD-03")),
        ("billing", ranking("CARD-03")),
        ("upi-shop", ranking("UPI-01", "UPI-02")),
        ("upi-person", ranking("UPI-02", "UPI-01")),
        ("atm-debited", ranking("S1")),
        ("atm-debited", ranking("ATM-01", status="insufficient_evidence")),
        ("atm-debited", ranking()),
    ]:
        report = draft.review_case(case, retrieve, blocked)
        assert report["route"] == "refer" and report["draft"] is None
        assert report["review"]["evidence"] is None


def test_changed_source_and_version_block_the_same_key(monkeypatch):
    for field, changed in (("edition", "retired"), ("source_id", "S1")):
        card = draft.BY_ID["ATM-01"].model_copy(update={field: changed})
        with monkeypatch.context() as ctx:
            ctx.setitem(draft.BY_ID, "ATM-01", card)
            assert draft.review_case("atm-debited", ranking("ATM-01"), blocked)["route"] == "refer"


def test_unavailable_index_refers_but_missing_or_untrusted_wording_uses_fixed_text():
    def broken(*_):
        raise ValueError("unavailable")

    assert draft.review_case("kyc", broken, blocked)["draft"] is None
    fixed = draft.review_case("kyc", ranking("KYC-01"))["draft"]
    for choose in (broken, lambda *_: "You will get a refund tomorrow."):
        report = draft.review_case("kyc", ranking("KYC-01"), choose)
        assert report["draft"] == fixed and report["review"]["wording"] == "fixed_fallback"


def test_drafts_accept_only_case_names_and_exports_reject_arbitrary_text(capsys):
    with pytest.raises(SystemExit):
        main(["lab", "draft", "some free text"])
    assert main(["lab", "explain", "custom", "--html"]) == 1
    assert "fixed examples" in capsys.readouterr().err
