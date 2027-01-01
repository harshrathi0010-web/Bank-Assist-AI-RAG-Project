"""FastAPI portal for local, fictional complaint handling."""

import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from threading import Lock, Thread
from typing import Literal

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..catalog import STORE
from ..desk import _open_tab, credential
from ..desk.templates import URGENT
from ..lab.evidence import HANDBOOK, SNAPSHOT
from ..lab.fixtures import BY_ID
from ..lab.intake import Answer, Language
from ..lab.selection import Selector
from .account_routes import routes, session_key
from .assistance import ISSUES, assist, suggestion
from .database import StorageError
from .identity import digest
from .store import NOTES, PEOPLE, Actor, Store, fail, require

STATIC = Path(__file__).parent / "static"
DATABASE = STORE / "platform" / "training.sqlite3"


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Chat(Body):
    text: str = Field(min_length=1, max_length=500, repr=False)
    language: Language = "en"


class Facts(Body):
    issue: str = Field(max_length=20)
    language: Language = "en"
    incident: str | None = None
    authorised: Answer = "unknown"
    debit: Answer = "unknown"
    domestic: bool = False

    @model_validator(mode="after")
    def consistent(self):
        if self.issue not in ISSUES:
            raise ValueError("Unknown category")
        if self.incident is not None:
            day = date.fromisoformat(self.incident)
            if day.isoformat() != self.incident or not date(2026, 1, 1) <= day <= SNAPSHOT:
                raise ValueError("Outside the training period")
        if self.issue in ("kyc", "receipt", "fraud", "other", "billing") and (
            self.authorised != "unknown" or self.debit != "unknown" or self.domestic
        ):
            raise ValueError("Inconsistent facts")
        return self


class Complaint(Facts):
    submission: str = Field(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    )


class Version(Body):
    version: int = Field(ge=1, le=2**31 - 1)


class FollowUp(Facts, Version):
    pass


class Setting(Version):
    active: bool


class Action(Version):
    action: Literal["start", "assign", "update", "resolve", "escalate", "close", "reopen", "rate"]
    assignee: str | None = Field(default=None, pattern=r"^(executive2?|u_[0-9a-f]{32})$")
    rating: int | None = Field(default=None, ge=1, le=5)
    note: Literal["reviewing", "specialist", "complete", "suggestion"] | None = None
    proposal: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def fields_match(self):
        for value, needed in (
            (self.assignee, self.action == "assign"),
            (self.rating, self.action == "rate"),
            (self.note, self.action == "update"),
            (self.proposal, self.note == "suggestion"),
        ):
            if (value is not None) != needed:
                raise ValueError("Invalid command fields")
        return self


class Access:
    """Keys grant fixed training roles. Short-lived sessions and drafts live in memory."""

    def __init__(self):
        self.keys = {person: secrets.token_urlsafe(32) for person in PEOPLE}
        self.sessions = {}
        self.proposals = {}
        self.chats = {}
        self.lock = Lock()

    def login(self, key):
        actor = next(
            (name for name, value in self.keys.items() if secrets.compare_digest(key, value)), None
        )
        if not actor:
            fail("Use a private link from this run.", 401)
        return self.issue(Actor(actor, *PEOPLE[actor]))

    def issue(self, actor, cookie=None):
        with self.lock:
            self.expire()
            if len(self.sessions) >= 200:
                fail("Too many training sessions.", 429)
            token = secrets.token_urlsafe(32)
            key = digest(cookie + ":" + token) if cookie else token
            self.sessions[key] = (actor, time.monotonic() + 3600)
            return token

    def revoke(self, key):
        with self.lock:
            self.sessions.pop(key, None)
            self.proposals.pop(key, None)
            self.chats.pop(key, None)

    def expire(self):
        for token, (_, until) in list(self.sessions.items()):
            if until <= time.monotonic():
                self.sessions.pop(token)
                self.proposals.pop(token, None)
                self.chats.pop(token, None)

    def user(self, token):
        with self.lock:
            self.expire()
            if token not in self.sessions:
                fail("Session ended. Please sign in again.", 401)
            return self.sessions[token][0]


def create_app(path=DATABASE, *, access=None, choose=None, accounts=None, chat_search="lite"):
    store = accounts.store if accounts else Store(path)
    access = access or Access()
    model = Lock()
    search = None

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if search is not None:
                search.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    token = Depends(session_key if accounts else credential)
    if accounts:
        if not accounts.initialized():
            raise StorageError("Create your first admin with accounts --init-admin USERNAME.")
        from ..conversation.context_builder import GUIDE
        from ..conversation.pipeline import Pipeline
        from ..conversation.retrieval import Search
        from ..conversation.routes import routes as chat_routes
        from .evidence_preview import routes as evidence_routes
        from .source_registry import Library
        from .source_routes import routes as source_routes

        search = Search(chat_search)
        routes(app, accounts, access)
        library = Library()
        source_routes(app, store, access, library)
        evidence_routes(app, store, access, library, search, Version, choose, model)
        chat_routes(app, store, access, Pipeline(search, choose, model), Complaint, library)
    else:

        @app.post("/v1/login")
        def login(key: str = token):
            return {"token": access.login(key)}

        @app.post("/v1/logout")
        def logout(key: str = token):
            access.revoke(key)
            return {"signed_out": True}

    @app.middleware("http")
    async def local(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin != "http://" + request.headers.get("host", ""):
            return JSONResponse({"detail": "Local workspace only."}, status_code=403)
        if (
            request.method == "POST"
            and request.headers.get("content-type", "").split(";")[0] != "application/json"
        ):
            return JSONResponse({"detail": "Use JSON."}, status_code=415)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; connect-src 'self'",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        if request.url.path.startswith("/v1/source-reviews"):
            return JSONResponse(
                {"detail": "Check the review fields, confirmation and date range."}, status_code=422
            )
        return JSONResponse(
            {
                "detail": "Check your username and passphrase. Use a valid invitation when joining staff."
                if request.url.path in {"/v1/register", "/v1/join", "/v1/login", "/v1/password"}
                else "Check your selections and the fictional incident date."
            },
            status_code=422,
        )

    @app.exception_handler(StorageError)
    @app.exception_handler(sqlite3.Error)
    async def unavailable(request, exc):
        return JSONResponse(
            {"detail": "Storage is unavailable. Refresh before retrying."}, status_code=503
        )

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/assets/{name}")
    def asset(
        name: Literal[
            "app.css", "app.js", "art.svg", "chat.css", "chat.js", "sources.js", "sources.css"
        ],
    ):
        return FileResponse(
            STATIC / name,
            media_type={
                "app.js": "text/javascript",
                "chat.js": "text/javascript",
                "sources.js": "text/javascript",
                "sources.css": "text/css",
                "chat.css": "text/css",
                "app.css": "text/css",
                "art.svg": "image/svg+xml",
            }[name],
        )

    @app.get("/health/live")
    def health():
        return {"status": "ok", "training": True, "accounts": bool(accounts)}

    @app.get("/v1/workspace")
    def workspace(key: str = token):
        actor = access.user(key)
        role, name = actor.role, actor.name
        data = store.listing(actor)
        if role == "admin":
            for entry in HANDBOOK:
                data["documents"][entry.key].update(
                    title=BY_ID[entry.key].title,
                    edition=entry.edition,
                    text=BY_ID[entry.key].section.text,
                )
                if accounts and entry.key in GUIDE:
                    data["documents"][entry.key]["customer_steps"] = GUIDE[entry.key].steps
        return {
            **data,
            "actor": actor.id,
            "role": role,
            "name": name,
            "last_day": SNAPSHOT.isoformat(),
            "issues": {k: v[:2] for k, v in ISSUES.items()},
            "urgent": URGENT,
            "notes": NOTES if role == "executive" else {},
            "qwen": bool(choose),
        }

    @app.post("/v1/assist")
    def chat(form: Chat, key: str = token):
        actor = access.user(key)
        require(actor, "customer")
        with store.connect(actor):
            return assist(form.text, form.language)

    @app.post("/v1/complaints")
    def create(form: Complaint, key: str = token):
        actor = access.user(key)
        ref = store.create(actor, form)
        return store.detail(actor, ref)

    @app.get("/v1/complaints/{ref}")
    def get(ref: str, key: str = token):
        return store.detail(access.user(key), ref)

    @app.post("/v1/complaints/{ref}/details")
    def complete(ref: str, form: FollowUp, key: str = token):
        actor = access.user(key)
        store.complete(actor, ref, form)
        return store.detail(actor, ref)

    @app.post("/v1/complaints/{ref}/suggest")
    def suggest(ref: str, form: Version, key: str = token):
        actor = access.user(key)
        require(actor, "executive")
        with store.connect(actor) as db:
            ticket = store.ticket(db, actor, ref, form.version)
            if ticket["status"] != "In review":
                fail()
            docs = store.documents(db)
        # No database write lock across retrieval or a local model call.
        if choose and not ticket["urgent"]:
            if not model.acquire(blocking=False):
                fail("Model busy. Try again later.", 429)
            try:
                result = suggestion(ticket, docs, choose)
            finally:
                model.release()
        else:
            result = suggestion(ticket, docs)
        with store.connect(access.user(key)) as db:
            store.ticket(db, actor, ref, form.version)
            if result["route"] == "guide":
                if docs != store.documents(db):
                    fail("The handbook changed during review.")
                code = secrets.token_urlsafe(18)
                with access.lock:
                    access.proposals[key] = (ref, form.version, code, result)
                return {**result, "proposal": code}
        return result

    @app.post("/v1/complaints/{ref}/actions")
    def change(ref: str, form: Action, key: str = token):
        actor = access.user(key)
        suggestion = None
        if form.proposal is not None:
            with access.lock:
                record = access.proposals.get(key)
            if not record or record[:3] != (ref, form.version, form.proposal):
                fail("Prepare a fresh suggestion.")
            suggestion = record[3]
        store.change(actor, ref, form, suggestion)
        return {"updated": True}

    @app.post("/v1/admin/{group}/{item}")
    def manage(group: Literal["team", "documents"], item: str, form: Setting, key: str = token):
        store.manage(access.user(key), group, item, form)
        return {"updated": True}

    return app


def serve(port, open_role, *, qwen=False, accounts=None, chat_search="lite"):
    import uvicorn

    access = Access()
    app = create_app(
        access=access,
        choose=Selector() if qwen else None,
        accounts=accounts,
        chat_search=chat_search,
    )
    links = {name: f"http://127.0.0.1:{port}/#{key}" for name, key in access.keys.items()}

    class LocalServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and accounts:
                url = f"http://127.0.0.1:{port}/"
                print("BankAssist local accounts · Fictional cases only.", url, flush=True)
                if open_role:
                    Thread(target=_open_tab, args=(url,), daemon=True).start()
            elif self.started:
                print(
                    "Local BankAssist training only. Keep these private role links off screenshots."
                )
                for name, url in links.items():
                    print(f"{name.title()} ({PEOPLE[name][1]}): {url}", flush=True)
                if open_role:
                    roles = (
                        ("customer", "executive", "admin") if open_role == "all" else (open_role,)
                    )
                    for role in roles:
                        Thread(target=_open_tab, args=(links[role],), daemon=True).start()

    server = LocalServer(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    if not server.started:
        raise SystemExit(uvicorn.config.STARTUP_FAILURE)
