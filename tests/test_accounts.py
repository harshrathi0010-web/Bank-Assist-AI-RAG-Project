"""Exercise registered users through HTTP, including the optional isolated PostgreSQL suite."""

import asyncio
import os
import secrets
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from bankassist.__main__ import main
from bankassist.platform import Access, cli, create_app
from bankassist.platform.database import StorageError
from bankassist.platform.identity import Accounts, Credentials
from bankassist.platform.store import Store

SECRET = "A fictional test passphrase " + secrets.token_hex(8)
ADMIN = {"username": "manager", "password": SECRET}
POSTGRES = os.getenv("BANKASSIST_TEST_POSTGRES_URL")


class Site:
    def __init__(self, path, dsn=None):
        self.path, self.dsn = path, dsn
        self.reset(first=True)

    def reset(self, first=False):
        self.accounts = Accounts(Store(self.path, accounts=True, dsn=self.dsn))
        if first:
            self.accounts.create(Credentials(**ADMIN), bootstrap=True)
        self.access = Access()
        self.app = create_app(accounts=self.accounts, access=self.access)

    def browser(self):
        return Tab(self)

    def admin(self):
        tab = self.browser()
        tab.call("login", ADMIN)
        return tab


class Tab:
    def __init__(self, site):
        self.site = site
        self.id = uuid4().hex
        self.cookies = httpx.Cookies()

    def request(self, path="workspace", data=None, code=200, **headers):
        async def send():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.site.app),
                base_url="http://127.0.0.1",
                cookies=self.cookies,
            ) as client:
                result = await client.request(
                    "GET" if data is None else "POST",
                    "/v1/" + path,
                    headers={"X-BankAssist-Tab": self.id, **headers},
                    json=data,
                )
                self.cookies = client.cookies
                return result

        response = asyncio.run(send())
        assert response.status_code in ((code,) if isinstance(code, int) else code), response.text[
            :120
        ]
        assert SECRET not in response.text
        return response

    def call(self, *args, **kwargs):
        return self.request(*args, **kwargs).json()

    def register(self, name, **kwargs):
        return self.call("register", {"username": name, "password": SECRET}, **kwargs)

    def join(self, name, invite, **kwargs):
        return self.call("join", {"username": name, "password": SECRET, "invite": invite}, **kwargs)


@pytest.fixture(params=["sqlite", "postgres"] if POSTGRES else ["sqlite"])
def site(tmp_path, request):
    path = tmp_path / "accounts.sqlite3"
    if request.param == "sqlite":
        yield Site(path)
        return

    import psycopg
    from psycopg import sql

    # The test URL is explicitly separate from the application URL.
    schema = "test_ba_" + uuid4().hex
    with psycopg.connect(POSTGRES, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            dsn = POSTGRES + ("&" if "?" in POSTGRES else "?") + "options=-csearch_path%3D" + schema
            yield Site(path, dsn)
            assert not path.exists()
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_registration_is_customer_only_and_session_is_tab_bound(site):
    user = site.browser()
    user.call(code=401)
    user.call("register", {**ADMIN, "role": "admin"}, 422)
    user.call("register", {**ADMIN, "username": "<script>"}, 422)
    user.call("register", {**ADMIN, "username": "other", "password": "short"}, 422)
    user.call("register", ADMIN, 401, **{"X-BankAssist-Tab": ""})
    user.call("register", ADMIN, 403, Origin="https://example.org")
    r = user.request("register", {"username": "Sparrow", "password": SECRET})
    assert (
        "HttpOnly" in r.headers["set-cookie"]
        and "samesite=strict" in r.headers["set-cookie"].lower()
    )
    assert r.json() == {"signed_in": True}
    data = user.call()
    assert data["role"] == "customer" and data["name"] == "sparrow"
    assert not {"audit", "staff", "documents"} & data.keys()
    user.call(code=401, **{"X-BankAssist-Tab": uuid4().hex})
    user.call("invitations", {}, 403)
    user.call("admin/team/executive", {"active": False, "version": 1}, 403)
    site.browser().register("SPARROW", code=409)
    old = site.browser()
    old.id = user.id
    old.cookies = httpx.Cookies(user.cookies)
    user.call("logout", {})
    old.call(code=401)
    with site.accounts.store.connect() as db:
        rows = db.execute("SELECT password_hash FROM members").fetchall()
        assert len({r["password_hash"] for r in rows}) == 2
        assert all(SECRET not in r["password_hash"] for r in rows)


def test_invites_replaced_cancelled_expired_and_consumed_once(site):
    admin = site.admin()
    agent = site.browser()
    first = admin.call("invitations", {})["invite"]
    second = admin.call("invitations", {})["invite"]
    agent.join("outdated", first, code=400)
    admin.call("invitations/cancel", {})
    agent.join("cancelled", second, code=400)
    expiring = admin.call("invitations", {})["invite"]
    with site.accounts.store.connect(write=True) as db:
        db.execute("UPDATE invites SET expires=0")
    agent.join("expired", expiring, code=400)
    code = admin.call("invitations", {})["invite"]
    agent.join("manager", code, code=409)
    agent.join("support", code)
    assert agent.call()["role"] == "executive"
    site.browser().join("latecomer", code, code=400)
    assert len(admin.call()["staff"]) == 1
    assert code not in str(admin.call()["audit"])


def test_assignment_review_suspend_and_reactivation(site):
    customer = site.browser()
    customer.register("test-user")
    path = "complaints"
    ticket = customer.call(
        path,
        {
            "issue": "atm",
            "incident": "2026-12-15",
            "submission": str(uuid4()),
            "domestic": True,
            "debit": "yes",
            "authorised": "yes",
        },
    )
    assert ticket["assignee"] is None
    path += "/" + ticket["ref"]
    other = site.browser()
    other.register("another")
    other.call(path, code=404)
    admin = site.admin()
    agent = site.browser()
    agent.join("agent.one", admin.call("invitations", {})["invite"])
    agent.call(path, code=404)
    staff = admin.call()["staff"][0]
    identifier = staff["id"]
    admin.call(path + "/actions", {"version": 1, "action": "assign", "assignee": identifier})
    agent.call(path + "/actions", {"version": 2, "action": "start"})
    proposal = agent.call(path + "/suggest", {"version": 3})
    agent.call(
        path + "/actions",
        {"version": 3, "action": "update", "note": "suggestion", "proposal": proposal["proposal"]},
    )
    assert customer.call(path)["events"][-1]["message"] == proposal["message"]
    assert not other.call()["tickets"] and not other.call()["agents"]
    admin.call("admin/team/" + identifier, {"active": False, "version": 1})
    assert customer.call(path)["status"] == "Escalated"
    agent.call(code=401)
    agent.call("login", {"username": "agent.one", "password": SECRET}, 403)
    admin.call("admin/team/" + identifier, {"active": True, "version": 2})
    agent.call(code=401)
    agent.call("login", {"username": "agent.one", "password": SECRET})
    assert not agent.call()["tickets"]
    assert admin.call()["audit"][0]["action"] == "Signed in"
    site.reset()
    customer.call(code=401)
    customer.call("login", {"username": "test-user", "password": SECRET})
    assert customer.call(path)["status"] == "Escalated"


def test_change_passphrase_evicts_every_session(site):
    a, b = site.admin(), site.admin()
    new = SECRET[::-1]
    a.call("password", {"current": "different", "replacement": new}, 400)
    a.call("password", {"current": SECRET, "replacement": new})
    a.call(code=401)
    b.call(code=401)
    b.call("login", ADMIN, 401)
    b.call("login", {**ADMIN, "password": new})
    assert b.call()["role"] == "admin"


def test_concurrent_redemption_and_duplicate_registration(site):
    code = site.admin().call("invitations", {})["invite"]

    def submit(name):
        return (
            site.browser()
            .request("join", {"username": name, "password": SECRET, "invite": code}, (200, 400))
            .status_code
        )

    def register(name):
        return (
            site.browser()
            .request("register", {"username": name, "password": SECRET}, (200, 409))
            .status_code
        )

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(submit, ("one", "two"))) == [200, 400]
        assert sorted(pool.map(register, ("alias", "ALIAS"))) == [200, 409]


def test_demo_login_and_admin_bootstrap_are_separate(site):
    tab = site.browser()
    tab.call("login", {}, 422, Authorization="Bearer " + site.access.keys["admin"])
    tab.call(code=401, Authorization="Bearer " + site.access.keys["admin"])
    with pytest.raises(HTTPException) as failure:
        site.accounts.create(Credentials(username="another", password=SECRET), bootstrap=True)
    assert failure.value.status_code == 409
    assert tab.call("login", {**ADMIN, "password": SECRET + "x"}, 401) == tab.call(
        "login", {**ADMIN, "username": "missing"}, 401
    )


def test_throttle_and_expiry(site):
    user = site.admin()
    token = next(iter(site.access.sessions))
    site.access.sessions[token] = (site.access.sessions[token][0], 0)
    user.call(code=401)
    for _ in range(6):
        user.call("login", {**ADMIN, "username": "demo"}, 401)
    user.call("login", {**ADMIN, "username": "demo"}, 429)


def test_sqlite_mode_guards_and_legacy_data(tmp_path):
    db = tmp_path / "old.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE tickets(ref TEXT)")
    with pytest.raises(StorageError):
        Store(db, accounts=True)
    path = tmp_path / "fresh.sqlite3"
    store = Store(path, accounts=True)
    with pytest.raises(StorageError):
        Store(path)
    with pytest.raises(StorageError):
        create_app(accounts=Accounts(store))
    with pytest.raises(StorageError):
        Store(tmp_path / "other.db", accounts=True, dsn="invalid")
    assert not (tmp_path / "other.db").exists()


def test_cli_bootstrap_and_later_runs(tmp_path, monkeypatch):
    monkeypatch.delenv("BANKASSIST_DATABASE_URL", raising=False)
    monkeypatch.setattr(cli, "DATABASE", tmp_path / "training.sqlite3")
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: SECRET)
    calls = []
    monkeypatch.setattr(cli, "serve", lambda *args, **kw: calls.append(args))
    assert main(["accounts", "--init-admin", "myadmin", "--open"]) == 0
    assert main(["accounts", "--init-admin", "second"]) == 1
    assert main(["accounts", "--port", "8032", "--open"]) == 0
    assert calls == [(8030, True), (8032, True)]
    assert (tmp_path / "accounts.sqlite3").exists()
    assert not (tmp_path / "training.sqlite3").exists()
