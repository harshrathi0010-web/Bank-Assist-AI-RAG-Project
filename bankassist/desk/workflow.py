"""Process-local review workflow. No real bank policy, persistent profiles or delivery channel."""

import secrets
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from threading import RLock
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..lab.draft import RULES, VERSION
from ..lab.evidence import HANDBOOK, SNAPSHOT, check
from ..lab.fixtures import BY_ID
from ..lab.intake import Intake, Language, assess
from .templates import render

SESSION_SECONDS = 30 * 60
Role = Literal["executive", "reviewer"]


class Message(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class DeskIntake(Intake):
    model_config = ConfigDict(strict=True)
    incident: str | None = Field(default=None, pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class RequestDraft(Message):
    form: DeskIntake
    reply: Language = "en"
    opening: Literal["standard", "empathetic", "local"] = "standard"


class Action(Message):
    ref: str = Field(pattern="^[a-f0-9]{16}$")
    action: Literal["approve", "reject", "flag", "copy", "edit"]


class Publication(Message):
    key: str = Field(pattern="^[A-Z]{3,4}-[0-9]{2}$")
    revision: int = Field(ge=1)
    active: bool


@dataclass
class Ticket:
    ref: str
    request: RequestDraft
    revision: int
    result: dict
    text: str | None
    status: str

    def view(self) -> dict:
        return {
            "ref": self.ref,
            "revision": self.revision,
            "status": self.status,
            "route": self.result["route"],
            "review": self.result["review"],
            "text": self.text,
            "reply": self.request.reply,
            "opening": self.request.opening,
        }


@dataclass
class Session:
    role: Role
    expires: float
    owner: str
    current: Ticket | None = None
    generation: int = 0
    intake_generation: int = 0


class Desk:
    def __init__(self, retrieve: Callable, choose: Callable, *, clock=time.monotonic):
        self.retrieve = retrieve
        self.choose = choose
        self.clock = clock
        self.keys = {role: secrets.token_urlsafe(32) for role in ("executive", "reviewer")}
        self.sessions: dict[str, Session] = {}
        self.revision = 1
        self.records = HANDBOOK
        self.events = deque(maxlen=200)
        self.flags: dict[str, dict] = {}
        self.lock = RLock()

    def _expire(self):
        for key in [k for k, s in self.sessions.items() if s.expires <= self.clock()]:
            del self.sessions[key]

    def login(self, key: str) -> dict:
        with self.lock:
            self._expire()
            for role, code in self.keys.items():
                if secrets.compare_digest(code, key):
                    if len(self.sessions) >= 64:
                        raise HTTPException(429, "Close an unused session or restart the desk.")
                    token = secrets.token_urlsafe(32)
                    self.sessions[token] = Session(
                        role, self.clock() + SESSION_SECONDS, secrets.token_hex(8)
                    )
                    return {"role": role, "token": token}
        raise HTTPException(401, "Open a current role link from the terminal.")

    def session(self, token: str, role: Role | None = None) -> Session:
        self._expire()
        session = self.sessions.get(token)
        if not session:
            raise HTTPException(401, "Session ended. Open a current link from the terminal.")
        if role and session.role != role:
            raise HTTPException(403, "This action is unavailable for this role.")
        return session

    def log(self, session, action, ticket=None, *, key=None, elapsed=None, ref=None):
        notes = ticket.result["review"] if ticket else {}
        self.events.appendleft(
            {
                "time": datetime.now(UTC).isoformat(timespec="seconds"),
                "action": action,
                "owner": session.owner,
                "role": session.role,
                "ref": ticket.ref if ticket else ref,
                "route": ticket.result["route"] if ticket else None,
                "language": ticket.request.reply if ticket else None,
                "reason": notes.get("reason"),
                "key": key or notes.get("top_match"),
                "wording": notes.get("wording"),
                "edition": VERSION,
                "revision": self.revision,
                "ms": elapsed,
            }
        )

    def _available(self, row):
        """Suppress unverified or deleted rows, even in the reviewer view."""
        proposed = tuple(
            replace(r, decision="demo_only") if r == row and r.decision == "withdrawn" else r
            for r in self.records
        )
        citation, _ = check(row.key, row.product, SNAPSHOT, proposed)
        return citation is not None

    def overview(self, token: str) -> dict:
        with self.lock:
            session = self.session(token)
            reviewer = session.role == "reviewer"
            events = [
                {k: v for k, v in e.items() if k != "owner"}
                for e in self.events
                if reviewer or e["owner"] == session.owner
            ]
            return {
                "role": session.role,
                "expires_in": max(0, session.expires - self.clock()),
                "revision": self.revision,
                "current": session.current.view() if session.current else None,
                "events": events,
                "flags": list(self.flags.values()) if reviewer else [],
                "rows": [
                    {
                        "key": r.key,
                        "title": BY_ID[r.key].title,
                        "step": RULES[r.key].step,
                        "active": r.decision == "demo_only",
                        "page": r.page,
                        "row": r.row,
                        "edition": r.edition,
                        "from": r.start,
                        "to": r.end,
                    }
                    for r in self.records
                    if self._available(r)
                ],
            }

    def prepare(self, token: str, request: RequestDraft) -> dict:
        with self.lock:
            session = self.session(token, "executive")
            if session.current and session.current.status in ("approved", "pending"):
                self.log(session, "edit", session.current)
            session.current = None
            session.generation += 1
            generation, revision, records = session.generation, self.revision, self.records

        # Keep model work outside the lock. An urgent request can supersede a slow search.
        start = self.clock()
        selector = self.choose if request.opening == "local" else None
        result = assess(request.form, self.retrieve, selector, records=records)
        text = render(result, request.reply, request.opening)
        ticket = Ticket(
            secrets.token_hex(8), request, revision, result, text, "pending" if text else "referred"
        )
        with self.lock:
            session = self.session(token, "executive")
            if session.generation != generation or (
                result["route"] == "guide" and revision != self.revision
            ):
                raise HTTPException(409, "The case or handbook changed. Prepare a fresh draft.")
            session.current = ticket
            self.log(session, "prepare", ticket, elapsed=round((self.clock() - start) * 1000))
            return ticket.view()

    def valid(self, ticket: Ticket) -> bool:
        """Replay deterministic checks with the original topic and the live handbook.

        No second generation or search. The stored winner cannot be specified by the browser.
        """
        notes = ticket.result["review"]
        if ticket.result["route"] == "guide" and ticket.revision != self.revision:
            return False
        request = ticket.request

        def winner(_):
            return {"status": "synthetic_only", "rankings": {"hybrid": [notes.get("top_match")]}}

        replay = assess(request.form, winner, records=self.records)
        # The selector may change only the greeting. Bind approval to the exact original choice.
        replay["review"]["wording"] = notes["wording"]
        return (
            replay["route"] == ticket.result["route"]
            and replay["review"] == notes
            and render(replay, request.reply, request.opening) == ticket.text
        )

    def act(self, token: str, action: Action) -> dict:
        with self.lock:
            session = self.session(token, "executive")
            ticket = session.current
            if not ticket or ticket.ref != action.ref:
                raise HTTPException(409, "This case has changed. Prepare a fresh draft.")
            op = action.action
            if op == "edit":
                self.log(session, op, ticket)
                session.current = None
                session.generation += 1
                return {"status": "discarded"}
            if op == "flag":
                if (
                    ticket.status not in ("pending", "approved")
                    or not ticket.result["review"]["evidence"]
                ):
                    raise HTTPException(409, "Only a current citation can be flagged.")
                key = ticket.result["review"]["top_match"]
                self.flags[ticket.ref] = {
                    "ref": ticket.ref,
                    "key": key,
                    "revision": ticket.revision,
                }
                ticket.status = "flagged"
            elif op == "reject" and ticket.status in ("pending", "approved"):
                ticket.status = "rejected"
            elif (op == "copy" and ticket.status == "approved") or (
                op == "approve" and ticket.status == "pending"
            ):
                if not self.valid(ticket):
                    ticket.status = "stale"
                    self.log(session, "invalidated", ticket)
                    raise HTTPException(409, "Review expired. Prepare a fresh draft.")
                ticket.status = "approved"
            else:
                raise HTTPException(409, "This action is unavailable for the current draft.")
            self.log(session, op, ticket)
            if op == "copy":
                return {"text": ticket.text}
            return ticket.view()

    def publish(self, token: str, change: Publication) -> dict:
        with self.lock:
            session = self.session(token, "reviewer")
            row = next((r for r in self.records if r.key == change.key), None)
            if not row:
                raise HTTPException(404, "Unknown training row.")
            if change.revision != self.revision or change.active == (row.decision == "demo_only"):
                raise HTTPException(409, "Handbook changed. Refresh the list first.")
            if change.active and not self._available(row):
                raise HTTPException(409, "The original training row is no longer available.")
            target = "demo_only" if change.active else "withdrawn"
            self.records = tuple(
                replace(r, decision=target) if r.key == row.key else r for r in self.records
            )
            self.revision += 1
            self.log(session, "restore" if change.active else "withdraw", key=change.key)
            for owner in self.sessions.values():
                ticket = owner.current
                if (
                    ticket
                    and ticket.result["route"] == "guide"
                    and ticket.status in ("pending", "approved")
                ):
                    ticket.status = "stale"
                    self.log(owner, "invalidated", ticket)
            return self.overview(token)

    def resolve(self, token: str, ref: str):
        with self.lock:
            session = self.session(token, "reviewer")
            flag = self.flags.pop(ref, None)
            if not flag:
                raise HTTPException(404, "This report is no longer open.")
            self.log(session, "resolved", key=flag["key"], ref=ref)
            return self.overview(token)
