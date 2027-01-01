"""Separate, staff-only decisions about individual verified PDF passages."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from ..catalog import STORE, read_catalog
from ..collection import MAX_BYTES, verify
from ..passages import Passage, VerifiedPages, read_corpus
from ..policy.evidence import decisions, fingerprint
from .store import fail, now, require

# One immutable event per transition. A version is one review of a specific
# extraction and scope. The sequence number also changes on approval/retirement.
SCHEMA = """
CREATE TABLE IF NOT EXISTS source_review_events (
    item TEXT NOT NULL,
    seq INTEGER NOT NULL CHECK(seq > 0),
    version INTEGER NOT NULL CHECK(version > 0),
    state TEXT NOT NULL CHECK(state IN ('pending','approved','rejected','retired')),
    revision TEXT NOT NULL,
    pdf TEXT NOT NULL,
    edition TEXT NOT NULL,
    bank TEXT NOT NULL CHECK(bank IN ('training-a','training-b')),
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL CHECK(valid_to >= valid_from),
    review_until TEXT NOT NULL,
    actor TEXT NOT NULL REFERENCES members(id),
    stamp TEXT NOT NULL,
    reason TEXT,
    CHECK((state IN ('pending','approved') AND reason IS NULL) OR
          (state IN ('rejected','retired') AND reason IS NOT NULL)),
    PRIMARY KEY(item,seq),
    UNIQUE(item,version,state)
)
"""
REASONS = {
    "transcription": "Incorrect extraction or missing conditions",
    "scope": "Scope or dates need correction",
    "replaced": "A newer edition is available",
    "withdrawn": "Source withdrawn or unavailable",
    "recheck": "Needs a fresh review",
}


def today():
    return datetime.now(UTC).date()


@dataclass(frozen=True)
class Evidence:
    passage: Passage
    extraction: str

    @property
    def revision(self):
        return fingerprint(self.passage)

    def describe(self):
        p = self.passage
        return {
            "source": p.source_id,
            "pdf": p.sha256,
            "publisher": p.publisher,
            "edition": p.edition,
            "title": p.title,
            "scope_note": p.scope_note,
            "revision": self.revision,
            "extraction": self.extraction,
            "locator": p.section.locator,
            "heading": p.section.heading,
            "text": p.section.text,
            "pages": p.section.pages,
            "conditions": p.section.context,
            "context_pages": p.section.context_pages,
            "topics": p.section.topics,
        }


def usable(p: Passage):
    section = p.section
    return (
        p.id == f"{p.source_id}:{p.sha256}:{section.locator}"
        and p.review_status == "candidate"
        and bool(section.text.strip())
        and bool(section.pages)
        and min(section.pages + section.context_pages) > 0
        and bool(section.context.strip()) == bool(section.context_pages)
        and (p.source_id != "S1" or section.context_pages)
    )


class Library:
    """Read trusted local inputs only. No downloads, vector index or user-supplied paths."""

    def __init__(self, root: Path = STORE):
        self.root = root
        self.lock = Lock()
        self._verified = VerifiedPages()

    def scan(self):
        # Avoid piling up PDF parsing jobs on a small laptop. Never take a
        # database writer lock or a chat model lock while parsing documents.
        with self.lock:
            try:
                corpus = read_corpus(read_catalog(), self.root, self._verified)
                states = decisions(self.root / "policy")
            except (OSError, ValueError):
                return {}, {"Library": "Check the source register and local extraction reviews."}
        issues = dict(corpus.skipped)
        for source in corpus.rejected:
            issues[source] = "PDF or native page verification failed"
        items = {}
        for p in corpus.passages:
            key = f"{p.source_id}:{p.section.locator}"
            if key in items or not usable(p):
                return {}, {"Library": "Ambiguous or incomplete passage metadata."}
            items[key] = Evidence(p, states.get(fingerprint(p), "unchecked"))
        return items, issues

    def pdf(self, checksum):
        try:
            source = next(s for s in read_catalog() if s.sha256 and s.sha256 == checksum)
            with (self.root / source.id / source.sha256 / "original.pdf").open("rb") as file:
                data = file.read(MAX_BYTES + 1)
            verify(source, data)
        except (StopIteration, OSError, ValueError):
            fail("That PDF is unavailable or has changed. Refresh source review.", 404)
        return data


def status(evidence, last, day):
    if evidence is None:
        return "unavailable"
    if evidence.extraction == "withdrawn":
        return "withdrawn"
    if last is None:
        return "candidate"
    if last["state"] in {"approved", "pending"}:
        if last["revision"] != evidence.revision:
            return "changed"
        if day.isoformat() > last["review_until"]:
            return "expired"
    return last["state"]


def latest(db, item):
    return db.execute(
        "SELECT * FROM source_review_events WHERE item=? ORDER BY seq DESC LIMIT 1", (item,)
    ).fetchone()


def same_view(command, last):
    if command.seq != (last["seq"] if last else 0):
        fail("Another reviewer changed this record. Refresh source review.")


def append(db, actor, command, evidence):
    item = command.item
    last = latest(db, item)
    same_view(command, last)
    day = today()
    if command.action == "submit":
        require(actor, "executive")
        if last and last["state"] in ("approved", "pending"):
            fail("Retire or reject the previous review before proposing a new version.")
        if (
            not evidence
            or evidence.revision != command.revision
            or evidence.extraction == "withdrawn"
        ):
            fail("The extraction changed or is unavailable. Refresh source review.")
        if command.review_until < day.isoformat():
            fail("The review deadline has passed.", 422)
        version = last["version"] + 1 if last else 1
        state = "pending"
        terms = (
            evidence.revision,
            evidence.passage.sha256,
            evidence.passage.edition,
            command.bank,
            command.valid_from,
            command.valid_to,
            command.review_until,
        )
        reason = None
    else:
        require(actor, "admin")
        required = "approved" if command.action == "retire" else "pending"
        if not last or last["state"] != required or last["revision"] != command.revision:
            fail("This decision no longer applies. Refresh source review.")
        if command.action == "approve":
            if last["actor"] == actor.id or status(evidence, last, day) != "pending":
                fail("A separate reviewer and the current, unexpired evidence are required.")
        version = last["version"]
        state = {"approve": "approved", "reject": "rejected", "retire": "retired"}[command.action]
        terms = tuple(
            last[k]
            for k in (
                "revision",
                "pdf",
                "edition",
                "bank",
                "valid_from",
                "valid_to",
                "review_until",
            )
        )
        reason = None if state == "approved" else command.reason
    db.execute(
        """INSERT INTO source_review_events
        (item,seq,version,state,revision,pdf,edition,bank,valid_from,valid_to,review_until,actor,stamp,reason)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (item, command.seq + 1, version, state, *terms, actor.id, now(), reason),
    )
    return {"state": state, "version": version, "seq": command.seq + 1}


def listing(db, items, issues):
    history = {}
    for record in db.execute(
        """SELECT e.*, m.name AS reviewer FROM source_review_events e
        JOIN members m ON m.id=e.actor ORDER BY e.item,e.seq DESC"""
    ):
        event = dict(record)
        event.pop("actor")
        history.setdefault(event["item"], []).append(event)
    day = today()
    rows = []
    for item in dict.fromkeys([*items, *history]):
        events = history.get(item, [])
        last = events[0] if events else None
        evidence = items.get(item)
        rows.append(
            {
                "item": item,
                "status": status(evidence, last, day),
                "evidence": evidence.describe() if evidence else None,
                "history": events,
            }
        )
    return {"items": rows, "issues": issues, "today": day.isoformat(), "reasons": REASONS}


def match(db, evidence, check):
    """Test a specific decision. Never select another bank or silently upgrade a version."""
    last = latest(db, check.item)
    if not last or last["seq"] != check.seq or last["revision"] != check.revision:
        return "stale"
    return eligibility(evidence, last, check.bank, check.incident)


def eligibility(evidence, last, bank, incident):
    """Shared by the staff exercise and the server-side ticket lookup."""
    current = status(evidence, last, today())
    if current != "approved":
        return current
    if last["bank"] != bank:
        return "different_bank"
    if not last["valid_from"] <= incident <= last["valid_to"]:
        return "outside_window"
    return "eligible"
