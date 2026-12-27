"""One local training database. Atomic changes and append-only ticket events."""

import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime

from fastapi import HTTPException

from ..lab.evidence import HANDBOOK
from .assistance import ISSUES

PEOPLE = {
    "customer": ("customer", "Aarav Mehta"),
    "customer2": ("customer", "Anika Roy"),
    "executive": ("executive", "Maya Singh"),
    "executive2": ("executive", "Kabir Shah"),
    "admin": ("admin", "Priya Rao"),
}
OPEN = ("Open", "In review")
SCHEMA = """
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
    if PEOPLE[actor][0] != role:
        fail("This role cannot perform that action.", 403)


class Store:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            db.executemany(
                "INSERT OR IGNORE INTO staff(id,active) VALUES(?,1)",
                [(key,) for key, (role, _) in PEOPLE.items() if role == "executive"],
            )
            db.executemany(
                "INSERT OR IGNORE INTO handbook(id,active) VALUES(?,1)",
                [(r.key,) for r in HANDBOOK],
            )

    @contextmanager
    def connect(self, actor=None, *, write=False):
        db = sqlite3.connect(self.path, timeout=2)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if actor and PEOPLE[actor][0] == "executive":
                if not db.execute(
                    "SELECT 1 FROM staff WHERE id=? AND active=1", (actor,)
                ).fetchone():
                    fail("This executive is paused.", 403)
            yield db
            db.commit()
        finally:
            db.close()

    @staticmethod
    def documents(db):
        return {r["id"]: dict(r) for r in db.execute("SELECT * FROM handbook")}

    @staticmethod
    def visibility(actor):
        role = PEOPLE[actor][0]
        if role == "customer":
            return "owner=?", (actor,)
        if role == "executive":
            return "assignee=?", (actor,)
        return "1", ()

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
            (ref, now(), actor, title, message, source),
        )

    @staticmethod
    def assign(db):
        row = db.execute("""SELECT s.id FROM staff s LEFT JOIN tickets t
                       ON t.assignee=s.id AND t.status IN ('Open','In review')
                       WHERE s.active=1 GROUP BY s.id ORDER BY count(t.ref),s.id LIMIT 1""").fetchone()
        return row["id"] if row else None

    def create(self, actor, form):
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
                "SELECT * FROM tickets WHERE owner=? AND submission=?", (actor, form.submission)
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
                    actor,
                    form.submission,
                    *incoming,
                    int(urgent),
                    "Escalated" if urgent else "Open",
                    agent,
                    stamp,
                    stamp,
                ),
            )
            self.event(db, ref, actor, "Complaint submitted")
            if urgent:
                self.event(db, ref, None, "Priority review requested")
            elif agent:
                self.event(db, ref, None, "Assigned to " + PEOPLE[agent][1])
            return ref

    def detail(self, actor, ref):
        with self.connect(actor) as db:
            row = self.ticket(db, actor, ref)
            row.pop("submission")
            row.pop("owner")
            events = db.execute("SELECT * FROM events WHERE ref=? ORDER BY id", (ref,))
            row["events"] = [
                {
                    "time": r["stamp"],
                    "title": r["title"],
                    "by": PEOPLE[r["actor"]][1] if r["actor"] else "BankAssist",
                    "message": r["message"],
                    "source": r["source"] if PEOPLE[actor][0] != "customer" else None,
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
            data = {"tickets": tickets}
            if PEOPLE[actor][0] == "admin":
                data["staff"] = [dict(r) for r in db.execute("SELECT * FROM staff ORDER BY id")]
                data["documents"] = self.documents(db)
            return data

    def manage(self, actor, group, key, change):
        require(actor, "admin")
        table = {"team": "staff", "documents": "handbook"}[group]
        with self.connect(actor, write=True) as db:
            changed = db.execute(
                f"UPDATE {table} SET active=?, version=version+1 WHERE id=? AND version=? AND active!=?",
                (change.active, key, change.version, change.active),
            )
            if changed.rowcount != 1:
                fail()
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
                    form.domestic,
                    urgent,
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
                status, title = "Open", "Assigned to " + PEOPLE[agent][1]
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
