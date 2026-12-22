"""Local-only review API tests. No ONNX downloads or Qdrant process required."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import httpx
import pytest
from fastapi import HTTPException

from bankassist.__main__ import main
from bankassist.desk import create_app
from bankassist.desk.workflow import SESSION_SECONDS, Action, Desk, Publication, RequestDraft
from bankassist.lab import draft, intake
from bankassist.lab.intake_eval import PROBES


def blocked(*_):
    pytest.fail("Unexpected model or search call")


def ranking(key):
    return {"status": "synthetic_only", "rankings": {"hybrid": [key]}}


def login(desk, role="executive"):
    return desk.login(desk.keys[role])["token"]


def atm(**options):
    return RequestDraft(
        form={"issue": "atm", "authorised": "yes", "debit": "yes", "incident": "2026-12-15"},
        **options,
    )


def act(desk, token, ticket, op):
    return desk.act(token, Action(ref=ticket["ref"], action=op))


def denied(code, function, *args):
    with pytest.raises(HTTPException) as error:
        function(*args)
    assert error.value.status_code == code


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_all_routes_have_reviewable_templates_or_withhold(lang):
    for probe in PROBES:
        desk = Desk(lambda query, p=probe: ranking(p.expected), blocked)
        token = login(desk)
        request = RequestDraft(form=probe.form.model_dump(), reply=lang)
        result = desk.prepare(token, request)
        assert result["route"] == probe.route
        assert result["reply"] == lang
        if probe.route == "refer":
            assert result["text"] is None
            denied(409, act, desk, token, result, "approve")
            continue
        assert result["status"] == "pending"
        if probe.route == "urgent":
            assert "1930" in result["text"] and "cybercrime.gov.in" in result["text"]
        if probe.route == "clarify":
            assert result["text"].endswith("?")
        if lang == "hi":
            assert any("\u0900" <= c <= "\u097f" for c in result["text"])
        denied(409, act, desk, token, result, "copy")
        act(desk, token, result, "approve")
        assert act(desk, token, result, "copy") == {"text": result["text"]}


def test_review_replays_without_retrieval_or_llm_and_edits_reset_approval():
    desk = Desk(lambda _: ranking("ATM-01"), lambda *_: "B")
    token = login(desk)
    original = desk.prepare(token, atm(opening="local"))
    assert original["text"].startswith(draft.OPENINGS[1])
    desk.retrieve, desk.choose = blocked, blocked
    act(desk, token, original, "approve")
    assert act(desk, token, original, "copy")["text"] == original["text"]
    act(desk, token, original, "edit")
    denied(409, act, desk, token, original, "copy")
    desk.retrieve = lambda _: ranking("ATM-01")
    updated = desk.prepare(token, atm(reply="hi"))
    assert updated["ref"] != original["ref"] and updated["status"] == "pending"
    denied(409, act, desk, token, original, "approve")
    act(desk, token, updated, "reject")
    denied(409, act, desk, token, updated, "approve")


def test_tampering_and_changed_evidence_invalidate_copy(monkeypatch):
    desk = Desk(lambda _: ranking("ATM-01"), blocked)
    token = login(desk)
    result = desk.prepare(token, atm())
    desk.sessions[token].current.text = "Refund guaranteed"
    denied(409, act, desk, token, result, "approve")
    other = desk.prepare(token, atm())
    act(desk, token, other, "approve")
    monkeypatch.delitem(draft.RULES, "ATM-01")
    denied(409, act, desk, token, other, "copy")
    assert desk.overview(token)["current"]["status"] == "stale"
    assert "ATM-01" not in [r["key"] for r in desk.overview(token)["rows"]]
    reviewer = login(desk, "reviewer")
    desk.publish(reviewer, Publication(key="ATM-01", revision=1, active=False))
    denied(409, desk.publish, reviewer, Publication(key="ATM-01", revision=2, active=True))


def test_rbac_session_isolation_withdrawal_and_reactivation():
    desk = Desk(lambda _: ranking("ATM-01"), blocked)
    executive, second, reviewer = login(desk), login(desk), login(desk, "reviewer")
    result = desk.prepare(executive, atm())
    denied(403, desk.prepare, reviewer, atm())
    denied(409, act, desk, second, result, "approve")
    assert not desk.overview(second)["events"]
    act(desk, executive, result, "approve")
    change = Publication(key="ATM-01", revision=1, active=False)
    denied(403, desk.publish, executive, change)
    desk.publish(reviewer, change)
    denied(409, desk.publish, reviewer, change)
    denied(409, act, desk, executive, result, "copy")
    assert desk.prepare(second, atm())["route"] == "refer"
    desk.publish(reviewer, Publication(key="ATM-01", revision=2, active=True))
    denied(409, act, desk, executive, result, "copy")
    assert desk.prepare(executive, atm())["status"] == "pending"


def test_flag_makes_review_item_without_policy_change_or_raw_logs():
    desk = Desk(lambda _: ranking("ATM-01"), blocked)
    agent, reviewer = login(desk), login(desk, "reviewer")
    result = desk.prepare(agent, atm())
    act(desk, agent, result, "flag")
    denied(409, act, desk, agent, result, "approve")
    assert desk.overview(agent)["flags"] == []
    assert desk.overview(reviewer)["flags"][0]["key"] == "ATM-01"
    denied(403, desk.resolve, agent, result["ref"])
    assert desk.resolve(reviewer, result["ref"])["flags"] == []
    assert desk.revision == 1
    events = json.dumps(desk.overview(reviewer)["events"])
    assert all(
        s not in events
        for s in (agent, reviewer, result["text"], "2026-12-15", intake.PROMPTS["atm"][0])
    )


def test_urgent_case_supersedes_slow_guide():
    started, release = Event(), Event()

    def slow(query):
        started.set()
        assert release.wait(5)
        return ranking("ATM-01")

    desk = Desk(slow, blocked)
    agent = login(desk)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(desk.prepare, agent, atm())
        assert started.wait(5)
        try:
            urgent = desk.prepare(
                agent, RequestDraft(form={"issue": "kyc", "also": "fraud"}, opening="local")
            )
        finally:
            release.set()
        assert urgent["route"] == "urgent" and urgent["review"]["follow_up"] == ["kyc"]
        denied(409, first.result)
    assert desk.overview(agent)["current"]["ref"] == urgent["ref"]


def test_desk_api_access_expiry_and_request_boundaries():
    async def exercise():
        now = [0]
        desk = Desk(blocked, blocked, clock=lambda: now[0])
        transport = httpx.ASGITransport(app=create_app(desk))
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8010") as c:
            for path in ("/", "/desk.css", "/desk.js"):
                resp = await c.get(path)
                assert resp.status_code == 200 and resp.headers["cache-control"] == "no-store"
                assert all(key not in resp.text for key in desk.keys.values())
            assert (await c.get("/api/workspace")).status_code == 401
            assert (await c.get("/", headers={"Host": "example.invalid"})).status_code == 400
            assert (
                await c.post("/api/login", headers={"Origin": "https://example.invalid"})
            ).status_code == 403
            c.headers["Authorization"] = "Bearer " + desk.keys["executive"]
            login_result = (await c.post("/api/login")).json()
            c.headers["Authorization"] = "Bearer " + login_result["token"]
            assert (await c.get("/api/workspace")).json()["role"] == "executive"
            for form in (
                {"issue": "atm", "note": "secret-marker"},
                {"issue": "atm", "incident": "secret-marker"},
            ):
                bad = await c.post("/api/prepare", json={"form": form})
                assert bad.status_code == 422 and "secret-marker" not in bad.text
            ok = await c.post(
                "/api/prepare", json={"form": {"issue": "atm", "urgent": True}, "opening": "local"}
            )
            assert ok.json()["route"] == "urgent"
            now[0] += SESSION_SECONDS
            assert (await c.get("/api/workspace")).status_code == 401

    asyncio.run(exercise())


def test_command_uses_separate_port(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "bankassist.desk.serve", lambda port, open_role: calls.append((port, open_role))
    )
    assert main(["desk"]) == 0
    assert main(["desk", "--open"]) == 0
    assert main(["desk", "--open", "reviewer", "--port", "8011"]) == 0
    assert calls == [(8010, None), (8010, "executive"), (8011, "reviewer")]
    with pytest.raises(SystemExit):
        main(["desk", "--open", "other"])
    with pytest.raises(SystemExit):
        main(["desk", "--port", "0"])


@pytest.mark.parametrize("ready", [True, False])
def test_only_launch_after_server_startup(monkeypatch, capsys, ready):
    import webbrowser

    import uvicorn

    desk = Desk(blocked, blocked)
    calls = []
    opened = Event()

    def open_tab(url):
        calls.append(url)
        opened.set()
        return True

    async def fake_startup(self, sockets=None):
        assert not calls
        self.started = ready

    def run_until_stop(self):
        asyncio.run(self.startup())
        if self.started:
            raise KeyboardInterrupt

    monkeypatch.setattr("bankassist.desk.new_desk", lambda: desk)
    monkeypatch.setattr(uvicorn.Server, "startup", fake_startup)
    monkeypatch.setattr(uvicorn.Server, "run", run_until_stop)
    monkeypatch.setattr(webbrowser, "open_new_tab", open_tab)
    args = ["desk", "--port", "8011", "--open"]
    if ready:
        assert main(args) == 0
        assert opened.wait(3)
        assert calls == ["http://127.0.0.1:8011/#" + desk.keys["executive"]]
    else:
        with pytest.raises(SystemExit) as exc:
            main(args)
        assert exc.value.code == uvicorn.config.STARTUP_FAILURE
        assert not calls
        assert not capsys.readouterr().out


def test_browser_unavailable_keeps_link_private_in_error(monkeypatch, capsys):
    import webbrowser

    from bankassist.desk import _open_tab

    monkeypatch.setattr(webbrowser, "open_new_tab", lambda url: False)
    _open_tab("http://127.0.0.1:8010/#private-test-value")
    output = capsys.readouterr().out
    assert "Browser did not open" in output and "private-test-value" not in output
