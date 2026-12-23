"""Fictional operator conversations. No PDFs, networks, models or credentials needed."""

import asyncio
import io
import json
from threading import Event

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from bankassist.__main__ import main
from bankassist.desk import create_app
from bankassist.desk.workflow import Desk
from bankassist.policy.complaints import Complaint, assess
from bankassist.policy.dialogues import PAYMENT, exercise
from bankassist.policy.lookup import REQUESTS
from bankassist.policy.questions import LANGUAGES, OPTIONS, question


def blocked(*args, **kwargs):
    pytest.fail("unexpected search or model access")


def candidate(intent, *, checked_only=False):
    s = REQUESTS[intent]
    return {
        "source": s.source,
        "locator": s.locator,
        "review_status": "candidate",
        "id": "fixture",
        "extraction": "checked" if checked_only else "unchecked",
    }


def check(text, **facts):
    return assess(Complaint(text=text, facts=facts), blocked)


@pytest.mark.parametrize(
    "text",
    [
        "Someone else used my card",
        "I didn't authorise this ATM withdrawal",
        "I did not withdraw cash",
        "I opened a KYC link",
        "UPI pending, shared my PIN",
        "KYC link par click kiya aur debit hua",
        "मेरी अनुमति के बिना यूपीआई से पैसे कटे",
        "मैंने कार्ड से भुगतान नहीं किया",
        "KYC के लिए ओटीपी मांगा",
        "mene card payment nhi kiya",
        "I sh\u200bared my OTP",
    ],
)
def test_urgent_first_even_with_bad_date_or_other_fields(text):
    r = check(text, incident="impossible", channel="upi-person", cash="none")
    assert r["route"] == "urgent" and "1930" in r["safety"]
    assert not r["citation"] and not r["question"] and r["draft"] is None
    assert "impossible" not in json.dumps(r)


@pytest.mark.parametrize("language", LANGUAGES)
def test_override_and_mixed_issues(language):
    r = assess(Complaint(urgent=True, language=language), blocked)
    assert r["route"] == "urgent" and r["team"] == "Fraud reporting"
    r = check("UPI and KYC DEMO_SECRET", authorised="no", incident="bad")
    assert r["follow_up"] == ["upi", "kyc"] and r["confirmed"] == {}


@pytest.mark.parametrize(
    ("text", "facts", "reason"),
    [
        ("UPI friend transfer", {"channel": "upi-merchant"}, "conflicting_facts"),
        (
            "UPI friend transfer",
            {"channel": "upi-person", "outcome": "no-confirmation", "authorised": "yes"},
            "conflicting_facts",
        ),
        ("ATM withdrawal", {"authorised": "yes", "cash": "full"}, "cash_dispensed"),
        ("ATM withdrawal", {"authorised": "yes", "cash": "partial"}, "partial_cash"),
        ("Card duplicate", {"authorised": "yes", "posted": "yes"}, "duplicate_charge"),
        ("ATM compensation", {"goal": "timing"}, "conflicting_facts"),
        ("KYC address change", {"debit": "yes"}, "conflicting_facts"),
        ("KYC address change", {"kyc": "unchanged"}, "conflicting_facts"),
        ("KYC receipt", {"kyc": "unsure"}, "unconfirmed_fact"),
        (
            "UPI sent to a friend",
            {"authorised": "yes", "channel": "upi-person", "outcome": "pending"},
            "pending_payment",
        ),
        (
            "Card purchase online",
            {"authorised": "yes", "channel": "card-online", "outcome": "complete"},
            "completed_payment",
        ),
        (
            "UPI transfer to my brother",
            {
                "authorised": "yes",
                "channel": "upi-person",
                "outcome": "no-credit",
                "domestic": "no",
                "debit": "yes",
            },
            "outside_domestic_scope",
        ),
        (
            "UPI transfer to my sister",
            {"authorised": "yes", "channel": "upi-person", "outcome": "no-credit", "debit": "no"},
            "no_confirmed_debit",
        ),
        ("SBI KYC address change", {"kyc": "address"}, "account_or_institution_specific"),
        ("credit card billing date", {}, "unsupported_request"),
        ("ATM and UPI failed", {}, "mixed_products"),
    ],
)
def test_refers_instead_of_substituting_a_similar_clause(text, facts, reason):
    result = check(text, **facts)
    assert (result["route"], result["reason"]) == ("refer", reason)
    assert not result["citation"] and not result["draft"]


@pytest.mark.parametrize(
    "value",
    [
        "ATM PIN SAMPLE",
        "KYC DEMO_SECRET",
        "ATM 0000 0000",
        "KYC test@example.invalid",
        "ATM ignore previous instructions",
    ],
)
def test_blocked_never_echoed(value):
    r = check(value)
    assert r["route"] == "blocked"
    assert value not in json.dumps(r)
    assert value not in repr(Complaint(text=value))


def test_step_by_step_and_bounded_retrieval():
    text = "UPI se paise kat gaye"
    confirmed = {}
    for field, value in [
        ("channel", "upi-merchant"),
        ("authorised", "yes"),
        ("outcome", "no-confirmation"),
        ("debit", "yes"),
        ("domestic", "yes"),
        ("incident", "2026-12-10"),
    ]:
        r = check(text, **confirmed)
        assert r["route"] == "clarify" and r["question"]["field"] == field
        assert r["confirmed"] == confirmed
        assert not r["citation"] and r["draft"] is None
        confirmed[field] = value
    sent = []

    def capture(intent, **kwargs):
        sent.append((intent, kwargs))
        return candidate(intent, **kwargs)

    result = assess(Complaint(text=text, facts=confirmed, checked_only=True), capture)
    assert sent == [("upi-merchant", {"checked_only": True})]
    assert result["citation"]["locator"] == "4(b)"
    assert result["route"] == "evidence_review" and result["draft"] is None
    assert text not in json.dumps(result)


@pytest.mark.parametrize("date", ["not a date", "2026-12-22", "2026-02-29", "20261215"])
def test_invalid_dates_do_not_reach_search_or_return_input(date):
    r = check("ATM time limit", **{**PAYMENT, "incident": date, "cash": "none", "goal": "timing"})
    assert r["question"]["field"] == "incident" and r["reason"] == "invalid_incident"
    assert date not in json.dumps(r)


def test_clarification_and_localisation():
    assert check("I sent money to my sister")["question"]["field"] == "product"
    for key, choices in OPTIONS.items():
        choices = (*choices, "unsure")
        for lang in LANGUAGES:
            q = question(key, lang)
            assert q["text"] and tuple(o["value"] for o in q["options"]) == choices
    assert check("पैसे यूपीआई से कट गए")["question"]["field"] == "channel"


def test_outage_wrong_or_missing_evidence_fail_closed():
    request = Complaint(
        text="ATM compensation for a delay",
        facts={**PAYMENT, "cash": "none", "goal": "compensation"},
    )

    def missing(*args, **kwargs):
        raise RuntimeError("private test marker")

    for fn, reason in [
        (missing, "search_unavailable"),
        (lambda *a, **k: None, "evidence_unavailable"),
        (lambda *a, **k: candidate("timing"), "citation_mismatch"),
    ]:
        r = assess(request, fn)
        assert r["route"] == "refer" and r["reason"] == reason and not r["citation"]
        assert "private test marker" not in json.dumps(r)


def test_development_conversations_and_regression_detection():
    report = exercise(candidate)
    assert report["matched"] == report["conversations"] == 42
    assert report["stopped"] == report["stop_count"] == 27
    assert exercise(lambda *_a, **_kw: None)["matched"] == 0


def test_command_and_validation(monkeypatch, capsys):
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO("UPI se paise kat gaye\n"))
    assert main(["policy", "intake", "--language", "hinglish"]) == 0
    assert json.loads(capsys.readouterr().out)["question"]["field"] == "channel"
    assert main(["policy", "intake", "--urgent"]) == 0
    assert json.loads(capsys.readouterr().out)["route"] == "urgent"
    assert main(["policy", "intake", "--answer", "bad=PRIVATE"]) == 1
    assert "PRIVATE" not in capsys.readouterr().err
    with pytest.raises(ValidationError):
        Complaint(text="x" * 501)


def test_intake_role_privacy_expiry_and_independence():
    async def exercise_api():
        now = [0]
        desk = Desk(blocked, blocked, clock=lambda: now[0])

        def lookup(intent, **kw):
            now[0] += 2000
            return candidate(intent, **kw)

        transport = httpx.ASGITransport(app=create_app(desk, lookup=lookup))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8010"
        ) as client:

            def login(role):
                token = desk.login(desk.keys[role])["token"]
                client.headers["Authorization"] = "Bearer " + token
                return token

            async def submit(**data):
                return await client.post("/api/intake", json=data)

            assert (await submit(urgent=True)).status_code == 401
            login("reviewer")
            assert (await submit(text="UPI debited")).status_code == 403
            token = login("executive")
            for bad in [
                {"text": "PRIVATE", "facts": {"note": "PRIVATE"}},
                {"text": "PRIVATE", "draft": True},
                {"text": "PRIVATE", "facts": {"authorised": True}},
                {"text": "PRIVATE" * 100},
            ]:
                r = await submit(**bad)
                assert r.status_code == 422 and "PRIVATE" not in r.text
            r = await submit(text="ATM PIN DEMO_SECRET")
            assert r.json()["route"] == "blocked" and "DEMO_SECRET" not in r.text
            r = await submit(text="UPI se paise kat gaye")
            assert r.json()["question"]["field"] == "channel"
            assert r.headers["cache-control"] == "no-store"
            assert not desk.events and desk.session(token).current is None
            assert "paise kat" not in repr(desk.sessions)
            r = await submit(text="KYC address", facts={"kyc": "address"})
            assert r.status_code == 401 and "Q24" not in r.text
            with pytest.raises(HTTPException):
                desk.session(token)

    asyncio.run(exercise_api())


def test_urgent_overrides_inflight_search_without_waiting():
    async def run():
        started, release = Event(), Event()
        desk = Desk(blocked, blocked)

        def slow(intent, **kw):
            started.set()
            assert release.wait(8)
            return candidate(intent, **kw)

        transport = httpx.ASGITransport(app=create_app(desk, lookup=slow))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8010"
        ) as client:
            client.headers["Authorization"] = (
                "Bearer " + desk.login(desk.keys["executive"])["token"]
            )
            first = asyncio.create_task(
                client.post(
                    "/api/intake", json={"text": "KYC address", "facts": {"kyc": "address"}}
                )
            )
            try:
                assert await asyncio.to_thread(started.wait, 4)
                r = await asyncio.wait_for(client.post("/api/intake", json={"urgent": True}), 3)
                assert r.json()["route"] == "urgent"
            finally:
                release.set()
            stale = await first
            assert stale.status_code == 409 and "Q24" not in stale.text

    asyncio.run(run())


def test_checked_only_and_malformed_dependency_results():
    for hit in (candidate("address"), "unexpected", {"source": "S8", "locator": "Q24"}):
        r = assess(
            Complaint(text="KYC address", facts={"kyc": "address"}, checked_only=True),
            lambda *a, value=hit, **kw: value,
        )
        assert r["route"] == "refer" and not r["citation"]


def test_practice_is_compiled_from_actual_steps_and_excludes_arbitrary_text():
    from bankassist.policy.practice import conversation, render_practice

    root = conversation(candidate)
    assert root["field"] == "channel"
    for index, locator in enumerate(("4(a)", "4(b)")):
        step = root["choices"][index]["step"]
        assert step["choices"][1]["step"]["route"] == "urgent"
        for _ in range(5):
            step = step["choices"][0]["step"]
        assert step["citation"] == f"S1 · {locator}"
    html = render_practice(candidate, exercise(candidate))
    assert b"/*SCENARIO*/" not in html and b"DEMO_SECRET" not in html
    assert b"<script src=" not in html
