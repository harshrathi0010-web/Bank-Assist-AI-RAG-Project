"""One local training database. Atomic changes and append-only ticket events."""

import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException

from ..lab.evidence import HANDBOOK
from .assistance import ISSUES
from .database import Database, StorageError

TrainingBank = Literal["training-a", "training-b"]

PEOPLE = {
    "customer": ("customer", "Aarav Mehta"),
    "customer2": ("customer", "Anika Roy"),
    "executive": ("executive", "Maya Singh"),
    "executive2": ("executive", "Kabir Shah"),
    "admin": ("admin", "Priya Rao"),
}
OPEN = ("Open", "In review")


@dataclass(frozen=True)
class Actor:
    id: str
    role: str
    name: str
    generation: int = 0


SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('customer','executive','admin')),
    name TEXT NOT NULL UNIQUE, password_hash TEXT, generation INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS sole_admin ON members(role) WHERE role='admin';
CREATE TABLE IF NOT EXISTS invites (
    digest TEXT PRIMARY KEY, expires BIGINT NOT NULL, created_by TEXT NOT NULL REFERENCES members(id));
CREATE TABLE IF NOT EXISTS chat_feedback (id TEXT PRIMARY KEY, helpful INTEGER NOT NULL CHECK(helpful IN (0,1)));
CREATE TABLE IF NOT EXISTS account_events (
    id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, actor TEXT REFERENCES members(id),
    action TEXT NOT NULL, subject TEXT REFERENCES members(id));
CREATE TABLE IF NOT EXISTS staff (
    id TEXT PRIMARY KEY, active INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS handbook (
    id TEXT PRIMARY KEY, active INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS tickets (
    ref TEXT PRIMARY KEY, owner TEXT NOT NULL, submission TEXT NOT NULL,
    issue TEXT NOT NULL, language TEXT NOT NULL, incident TEXT, domestic INTEGER NOT NULL,
    authorised TEXT NOT NULL, debit TEXT NOT NULL, urgent INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Open','In review','Escalated','Resolved','Closed')),
    assignee TEXT REFERENCES staff(id), created TEXT NOT NULL, updated TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1, rating INTEGER,
    UNIQUE(owner,submission));
CREATE TABLE IF NOT EXISTS chat_evidence_scope (
    ref TEXT PRIMARY KEY REFERENCES tickets(ref),
    bank TEXT NOT NULL CHECK(bank IN ('training-a','training-b')));
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, ref TEXT NOT NULL REFERENCES tickets(ref),
    stamp TEXT NOT NULL, actor TEXT, title TEXT NOT NULL,
    message TEXT, source TEXT);
CREATE INDEX IF NOT EXISTS ticket_events ON events(ref,id);
CREATE INDEX IF NOT EXISTS by_owner ON tickets(owner,updated);
CREATE INDEX IF NOT EXISTS by_assignee ON tickets(assignee,updated);
"""


def now():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def fail(message="This action no longer applies. Refresh the ticket.", status=409):
    raise HTTPException(status, message)


def require(actor, role):
    if actor.role != role:
        fail("This role cannot perform that action.", 403)


class Store:
    def __init__(self, path, *, accounts=False, dsn=None):
        self.database = Database(path, dsn)
        self.accounts = accounts
        with self.database.transaction(write=True) as db:
            # A demo key must never open a registered workspace, or vice versa.
            mode = "accounts-v1" if accounts else "demo-v1"
            db.execute(
                "CREATE TABLE IF NOT EXISTS bankassist_mode (id INTEGER PRIMARY KEY, mode TEXT NOT NULL)"
            )
            existing = db.execute("SELECT mode FROM bankassist_mode WHERE id=1").fetchone()
            if existing and existing["mode"] != mode:
                raise StorageError("This database belongs to a different BankAssist mode.")
            if not existing:
                if dsn is None:
                    legacy = db.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='tickets'"
                    ).fetchone()
                else:
                    legacy = db.execute("SELECT to_regclass('tickets') AS name").fetchone()["name"]
                if accounts and legacy:
                    raise StorageError(
                        "Choose a fresh accounts database. Demo tickets stay separate."
                    )
                db.execute("INSERT INTO bankassist_mode VALUES(1,?)", (mode,))
            ddl = (
                SCHEMA
                if dsn is None
                else SCHEMA.replace(
                    "id INTEGER PRIMARY KEY", "id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY"
                )
            )
            for statement in ddl.split(";"):
                if statement.strip():
                    db.execute(statement)
            if not accounts:
                for key, (role, name) in PEOPLE.items():
                    db.execute(
                        "INSERT INTO members(id,role,name) VALUES(?,?,?) ON CONFLICT(id) DO NOTHING",
                        (key, role, name),
                    )
                    if role == "executive":
                        db.execute(
                            "INSERT INTO staff(id,active) VALUES(?,1) ON CONFLICT(id) DO NOTHING",
                            (key,),
                        )
            for record in HANDBOOK:
                db.execute(
                    "INSERT INTO handbook(id,active) VALUES(?,1) ON CONFLICT(id) DO NOTHING",
                    (record.key,),
                )

    @contextmanager
    def connect(self, actor=None, *, write=False):
        with self.database.transaction(write=write) as db:
            if actor and self.accounts:
                member = db.execute(
                    "SELECT generation, role FROM members WHERE id=?", (actor.id,)
                ).fetchone()
                if (
                    not member
                    or member["generation"] != actor.generation
                    or member["role"] != actor.role
                ):
                    fail("Session ended. Sign in again.", 401)
            if actor and actor.role == "executive":
                if not db.execute(
                    "SELECT 1 FROM staff WHERE id=? AND active=1", (actor.id,)
                ).fetchone():
                    fail("This executive is paused.", 403)
            yield db

    @staticmethod
    def name(db, key):
        return db.execute("SELECT name FROM members WHERE id=?", (key,)).fetchone()["name"]

    @staticmethod
    def audit(db, actor, action, subject=None):
        db.execute(
            "INSERT INTO account_events(stamp,actor,action,subject) VALUES(?,?,?,?)",
            (now(), actor, action, subject),
        )

    @staticmethod
    def documents(db):
        return {r["id"]: dict(r) for r in db.execute("SELECT * FROM handbook")}

    @staticmethod
    def visibility(actor):
        role = actor.role
        if role == "customer":
            return "owner=?", (actor.id,)
        if role == "executive":
            return "assignee=?", (actor.id,)
        return "1=1", ()

    def ticket(self, db, actor, ref, version=None):
        where, params = self.visibility(actor)
        row = db.execute(
            f"SELECT * FROM tickets WHERE ref=? AND {where}", (ref, *params)
        ).fetchone()
        if not row:
            fail("Complaint not found.", 404)
        if version is not None and version != row["version"]:
            fail()
        return dict(row)

    @staticmethod
    def event(db, ref, actor, title, message=None, source=None):
        db.execute(
            "INSERT INTO events(ref,stamp,actor,title,message,source) VALUES(?,?,?,?,?,?)",
            (ref, now(), actor.id if actor else None, title, message, source),
        )

    @staticmethod
    def assign(db):
        row = db.execute("""SELECT s.id FROM staff s LEFT JOIN tickets t
                       ON t.assignee=s.id AND t.status IN ('Open','In review')
                       WHERE s.active=1 GROUP BY s.id ORDER BY count(t.ref),s.id LIMIT 1""").fetchone()
        return row["id"] if row else None

    @staticmethod
    def training_bank(db, ref):
        row = db.execute("SELECT bank FROM chat_evidence_scope WHERE ref=?", (ref,)).fetchone()
        return row["bank"] if row else None

    def create(self, actor, form, *, training_bank: TrainingBank | None = None):
        require(actor, "customer")
        urgent = form.issue == "fraud" or form.authorised == "no"
        incoming = (
            form.issue,
            form.language,
            form.incident,
            int(form.domestic),
            form.authorised,
            form.debit,
        )
        with self.connect(actor, write=True) as db:
            duplicate = db.execute(
                "SELECT * FROM tickets WHERE owner=? AND submission=?", (actor.id, form.submission)
            ).fetchone()
            if duplicate:
                if (
                    tuple(
                        duplicate[k]
                        for k in (
                            "issue",
                            "language",
                            "incident",
                            "domestic",
                            "authorised",
                            "debit",
                        )
                    )
                    != incoming
                    or self.training_bank(db, duplicate["ref"]) != training_bank
                ):
                    fail("Submission already used. Start a new complaint.")
                return duplicate["ref"]
            ref = "BA-" + secrets.token_hex(5).upper()
            stamp = now()
            agent = None if urgent else self.assign(db)
            db.execute(
                """INSERT INTO tickets(ref,owner,submission,issue,language,incident,domestic,
            authorised,debit,urgent,status,assignee,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    ref,
                    actor.id,
                    form.submission,
                    *incoming,
                    int(urgent),
                    "Escalated" if urgent else "Open",
                    agent,
                    stamp,
                    stamp,
                ),
            )
            if training_bank is not None:
                # Only the confirmed chat handoff can supply this field. Save it
                # atomically with the ticket and never persist the transcript.
                if not self.accounts or urgent:
                    fail("This ticket cannot request an evidence preview.", 422)
                db.execute(
                    "INSERT INTO chat_evidence_scope(ref,bank) VALUES(?,?)", (ref, training_bank)
                )
            self.event(db, ref, actor, "Complaint submitted")
            if urgent:
                self.event(db, ref, None, "Priority review requested")
            elif agent:
                self.event(db, ref, None, "Assigned to " + self.name(db, agent))
            return ref

    def detail(self, actor, ref):
        with self.connect(actor) as db:
            row = self.ticket(db, actor, ref)
            row.pop("submission")
            row.pop("owner")
            if self.accounts and (bank := self.training_bank(db, ref)):
                row["training_bank"] = bank
            events = db.execute(
                "SELECT e.*, m.name AS author FROM events e LEFT JOIN members m ON e.actor=m.id WHERE ref=? ORDER BY e.id",
                (ref,),
            )
            row["events"] = [
                {
                    "time": r["stamp"],
                    "title": r["title"],
                    "by": r["author"] or "BankAssist",
                    "message": r["message"],
                    "source": r["source"] if actor.role != "customer" else None,
                }
                for r in events
            ]
            return row

    def listing(self, actor):
        where, args = self.visibility(actor)
        with self.connect(actor) as db:
            tickets = [
                dict(r)
                for r in db.execute(
                    f"""SELECT ref,issue,status,created,updated,urgent,assignee,version,rating
                    FROM tickets WHERE {where} ORDER BY updated DESC""",
                    args,
                )
            ]
            visible_staff = {t["assignee"] for t in tickets}
            agents = {
                r["id"]: r["name"]
                for r in db.execute("SELECT id,name FROM members WHERE role='executive'")
                if actor.role == "admin" or r["id"] in visible_staff
            }
            data = {"tickets": tickets, "agents": agents}
            if actor.role == "admin":
                data["staff"] = [dict(r) for r in db.execute("SELECT * FROM staff ORDER BY id")]
                data["documents"] = self.documents(db)
                if self.accounts:
                    data["chat_ratings"] = dict(
                        db.execute(
                            "SELECT count(*) AS total,coalesce(sum(helpful),0) AS helpful FROM chat_feedback"
                        ).fetchone()
                    )
                    data["audit"] = [
                        dict(r)
                        for r in db.execute(
                            """SELECT a.stamp, a.action, m.name AS actor, s.name AS subject
                          FROM account_events a LEFT JOIN members m ON a.actor=m.id
                          LEFT JOIN members s ON a.subject=s.id ORDER BY a.id DESC LIMIT 30"""
                        )
                    ]
            return data

    def manage(self, actor, group, key, change):
        require(actor, "admin")
        table = {"team": "staff", "documents": "handbook"}[group]
        with self.connect(actor, write=True) as db:
            changed = db.execute(
                f"UPDATE {table} SET active=?, version=version+1 WHERE id=? AND version=? AND active!=?",
                (int(change.active), key, change.version, int(change.active)),
            )
            if changed.rowcount != 1:
                fail()
            if group == "team" and self.accounts:
                db.execute("UPDATE members SET generation=generation+1 WHERE id=?", (key,))
                self.audit(
                    db, actor.id, "Executive resumed" if change.active else "Executive paused", key
                )
            if group == "team" and not change.active:
                # Move live assignments back into the admin queue in the same transaction.
                for row in db.execute(
                    "SELECT ref FROM tickets WHERE assignee=? AND status IN ('Open','In review')",
                    (key,),
                ).fetchall():
                    db.execute(
                        """UPDATE tickets SET assignee=NULL,status='Escalated',version=version+1,
                                    updated=? WHERE ref=?""",
                        (now(), row["ref"]),
                    )
                    self.event(db, row["ref"], actor, "Reassignment requested")

    def complete(self, actor, ref, form):
        """Fill missing facts only. A changed ticket requires a fresh review."""
        require(actor, "customer")
        with self.connect(actor, write=True) as db:
            t = self.ticket(db, actor, ref, form.version)
            if t["status"] not in OPEN or t["urgent"]:
                fail()
            missing = {
                "incident": None,
                "domestic": False,
                "authorised": "unknown",
                "debit": "unknown",
            }
            updates = {
                k for k, value in form.model_dump(exclude={"version"}).items() if value != t[k]
            }
            if not updates:
                fail("Add a missing detail before saving.", 422)
            if any(k not in missing or t[k] != missing[k] for k in updates):
                fail("Confirmed details cannot be replaced.")
            urgent = form.authorised == "no"
            db.execute(
                """UPDATE tickets SET authorised=?,debit=?,incident=?,domestic=?,urgent=?,
                status=?,assignee=?,version=version+1,updated=? WHERE ref=?""",
                (
                    form.authorised,
                    form.debit,
                    form.incident,
                    int(form.domestic),
                    int(urgent),
                    "Escalated" if urgent else "Open",
                    None if urgent else t["assignee"],
                    now(),
                    ref,
                ),
            )
            self.event(db, ref, actor, "Details added for a fresh review")
            if urgent:
                self.event(db, ref, None, "Priority review requested")

    def change(self, actor, ref, cmd, proposal=None):
        with self.connect(actor, write=True) as db:
            t = self.ticket(db, actor, ref, cmd.version)
            status, agent, rating = t["status"], t["assignee"], t["rating"]
            message = source = None
            action = cmd.action
            if action == "assign":
                require(actor, "admin")
                if (
                    status not in (*OPEN, "Escalated")
                    or not db.execute(
                        "SELECT 1 FROM staff WHERE id=? AND active=1", (cmd.assignee,)
                    ).fetchone()
                ):
                    fail()
                if agent == cmd.assignee and status != "Escalated":
                    fail()
                agent = cmd.assignee
                status, title = "Open", "Assigned to " + self.name(db, agent)
            elif action == "escalate":
                if status not in OPEN:
                    fail()
                status, agent, title = "Escalated", None, "Escalated for specialist review"
            elif action in ("close", "reopen", "rate"):
                require(actor, "customer")
                if action == "rate":
                    if status not in ("Resolved", "Closed"):
                        fail()
                    rating, title = cmd.rating, "Feedback recorded"
                else:
                    if status != "Resolved":
                        fail()
                    if action == "close":
                        status, title = "Closed", "Resolution confirmed"
                    else:
                        agent = None if t["urgent"] else self.assign(db)
                        status = "Escalated" if t["urgent"] else "Open"
                        title, rating = "Reopened by customer", None
            else:
                require(actor, "executive")
                if status not in OPEN:
                    fail()
                if action == "start" and status == "Open":
                    status, title = "In review", "Review started"
                elif action == "update" and status == "In review":
                    title = "Support update"
                    if cmd.note == "suggestion":
                        if not proposal or t["urgent"]:
                            fail("Prepare a new suggestion before sending.")
                        entry = self.documents(db).get(proposal["key"])
                        if (
                            not entry
                            or not entry["active"]
                            or entry["version"] != proposal["revision"]
                            or ISSUES[t["issue"]][2] != entry["id"]
                        ):
                            fail("The source changed. Prepare another suggestion.")
                        message, source = proposal["message"], proposal["source"]
                    else:
                        message = NOTES[cmd.note]
                elif action == "resolve" and status == "In review":
                    latest = db.execute(
                        """SELECT message FROM events WHERE ref=? AND title='Support update'
                            AND id > (SELECT max(id) FROM events WHERE ref=? AND title='Review started')
                            ORDER BY id DESC LIMIT 1""",
                        (ref, ref),
                    ).fetchone()
                    if not latest or latest["message"] == NOTES["reviewing"]:
                        fail("Send a substantive update before proposing a resolution.")
                    status, title = "Resolved", "Resolution proposed"
                else:
                    fail()
            db.execute(
                """UPDATE tickets SET status=?,assignee=?,rating=?,updated=?,
                       version=version+1 WHERE ref=?""",
                (status, agent, rating, now(), ref),
            )
            self.event(db, ref, actor, title, message, source)


NOTES = {
    "reviewing": "We are reviewing the details of your complaint. You can follow progress in My Complaints.",
    "specialist": "This issue needs a specialist. Please use the official support channel of your bank.",
    "complete": "The training review is complete. Please confirm if your concern is resolved or reopen it for another review.",
}
