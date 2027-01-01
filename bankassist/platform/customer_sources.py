"""Publish a small, reviewed explanation independently of the internal PDF and staff draft."""

from dataclasses import dataclass

from ..conversation.escalation import PDF_INTENTS
from ..policy.evidence import digest
from ..policy.lookup import REQUESTS
from . import evidence_draft, evidence_preview, source_registry
from .store import fail, now, require

SCHEMA = """
CREATE TABLE IF NOT EXISTS customer_release_events (
    item TEXT NOT NULL,
    approval_seq INTEGER NOT NULL,
    change_no INTEGER NOT NULL CHECK(change_no > 0),
    wording TEXT NOT NULL,
    enabled INTEGER NOT NULL CHECK(enabled IN (0, 1)),
    actor TEXT NOT NULL REFERENCES members(id),
    stamp TEXT NOT NULL,
    PRIMARY KEY(item, approval_seq, change_no),
    FOREIGN KEY(item, approval_seq) REFERENCES source_review_events(item, seq)
)
"""

# Exact verified S1 passage fingerprints include metadata, shared terms and page numbers.
# A different PDF, parser result or source needs a fresh content review in code.
PINS = {
    "S1:1(a)": "eb5763b14f8fb087a826959f9408b1f5e4ffc35db9d288374f6dc1c123a44481",
    "S1:4(a)": "074ccd0124d90ec1ef2f6d3d50001eb6bb8e8aa6564727c1986257e0e2794651",
    "S1:4(b)": "9b994bd9e84f796f44abc4113d6410af547e3a35acc806b1856ece018ba3ffd4",
}

# Never use model output, a staff draft, the raw passage or its remedy as public copy.
# The second sentence is a training prompt, displayed separately from the sourced fact.
WORDING = {
    "atm": {
        "en": (
            "The document covers domestic ATM withdrawals where the account was debited but no cash came out.",
            "Check whether the debit still appears on your statement. If it does, you can raise a complaint for review.",
        ),
        "hi": (
            "दस्तावेज़ में भारत के भीतर एटीएम से निकासी का वह मामला है जिसमें खाते से पैसे कटे लेकिन नकदी नहीं मिली।",
            "देखें कि कटी हुई रकम वापस आई है या नहीं। अगर नहीं आई है, तो आप जाँच के लिए शिकायत दर्ज कर सकते हैं।",
        ),
        "hinglish": (
            "Document mein India ke andar ki ATM withdrawal ka case hai jahan paise kate lekin cash nahi mila.",
            "Statement mein dekhein ki paise wapas aaye hain ya nahi. Agar nahi aaye hain, toh review ke liye complaint raise kar sakte hain.",
        ),
    },
    "person": {
        "en": (
            "The document covers a domestic UPI transfer where the sender was debited and the recipient did not receive the money.",
            "Check whether the recipient has since received the money or the debit has been reversed. If neither happened, you can raise a complaint.",
        ),
        "hi": (
            "दस्तावेज़ में भारत के भीतर यूपीआई से पैसे भेजने का वह मामला है जिसमें भेजने वाले के पैसे कटे लेकिन पाने वाले को नहीं मिले।",
            "देखें कि अब पैसे मिल गए हैं या आपके खाते में वापस आ गए हैं। अगर दोनों में से कुछ नहीं हुआ है, तो आप शिकायत दर्ज कर सकते हैं।",
        ),
        "hinglish": (
            "Document mein India ke andar ki UPI transfer ka case hai jahan sender ke paise kate lekin receiver ko nahi mile.",
            "Check karein ki receiver ko paise mil gaye ya aapke account mein wapas aaye. Agar dono nahi hua, toh complaint raise kar sakte hain.",
        ),
    },
    "merchant": {
        "en": (
            "The document covers a domestic UPI purchase where the account was debited but the merchant received no payment confirmation.",
            "Check whether the shop has since received confirmation. If the payment is still unclear, you can raise a merchant payment complaint.",
        ),
        "hi": (
            "दस्तावेज़ में भारत के भीतर यूपीआई से खरीदारी का वह मामला है जिसमें पैसे कटे लेकिन दुकानदार को भुगतान की पुष्टि नहीं मिली।",
            "देखें कि दुकानदार को अब पुष्टि मिली है या नहीं। स्थिति साफ़ न हो तो आप भुगतान की शिकायत दर्ज कर सकते हैं।",
        ),
        "hinglish": (
            "Document mein India ke andar ki UPI purchase ka case hai jahan paise kate lekin dukandaar ko payment confirmation nahi mila.",
            "Check karein ki dukandaar ko ab confirmation mila hai ya nahi. Agar payment ka status clear nahi hai, toh complaint raise kar sakte hain.",
        ),
    },
}
SPECS = {issue: REQUESTS[intent] for issue, intent in PDF_INTENTS.items()}


def content(item, evidence):
    """Only project exact, pinned rows with both the finding and domestic condition intact."""
    if not evidence or item not in PINS or evidence.revision != PINS[item]:
        return None
    for issue, spec in SPECS.items():
        if item == f"{spec.source}:{spec.locator}" and evidence_draft.build(spec, "en", evidence):
            return {
                "wording": WORDING[issue],
                "citation": {
                    "publisher": "RBI",
                    "edition": evidence.passage.edition,
                    "row": spec.locator,
                    "page": 4,
                    "scope_page": 3,
                },
            }
    return None


def publication(db, item, approval, evidence):
    if source_registry.status(evidence, approval, source_registry.today()) != "approved":
        return None
    copy = content(item, evidence)
    if not copy:
        return None
    fingerprint = digest(copy)
    last = db.execute(
        """SELECT e.*, m.name AS reviewer FROM customer_release_events e
        JOIN members m ON m.id=e.actor WHERE e.item=? AND e.approval_seq=?
        ORDER BY e.change_no DESC LIMIT 1""",
        (item, approval["seq"]),
    ).fetchone()
    return {
        **copy,
        "fingerprint": fingerprint,
        "change": last["change_no"] if last else 0,
        "enabled": bool(last and last["enabled"] and last["wording"] == fingerprint),
        "reviewer": last["reviewer"] if last else None,
        "stamp": last["stamp"] if last else None,
    }


def set_release(db, actor, form, evidence):
    require(actor, "admin")
    approval = source_registry.latest(db, form.item)
    if (
        not approval
        or approval["state"] != "approved"
        or (approval["seq"], approval["revision"]) != (form.seq, form.revision)
    ):
        fail("Approval changed. Refresh source review.")
    if form.enabled:
        state = publication(db, form.item, approval, evidence)
        if not state or state["fingerprint"] != form.fingerprint or state["enabled"]:
            fail("The customer wording is unavailable or has changed. Refresh source review.")
    # Stopping an active release must also work when PDF storage is offline.
    last = db.execute(
        """SELECT change_no, enabled, wording FROM customer_release_events
        WHERE item=? AND approval_seq=? ORDER BY change_no DESC LIMIT 1""",
        (form.item, form.seq),
    ).fetchone()
    if form.change != (last["change_no"] if last else 0):
        fail("Another reviewer changed this release. Refresh source review.")
    if not form.enabled and (
        not last or not last["enabled"] or last["wording"] != form.fingerprint
    ):
        fail("That release is no longer active.")
    db.execute(
        """INSERT INTO customer_release_events
        (item,approval_seq,change_no,wording,enabled,actor,stamp) VALUES(?,?,?,?,?,?,?)""",
        (
            form.item,
            form.seq,
            form.change + 1,
            form.fingerprint,
            int(form.enabled),
            actor.id,
            now(),
        ),
    )
    return {"enabled": form.enabled, "change": form.change + 1}


@dataclass(frozen=True)
class Released:
    entry: evidence_preview.Approved
    change: int
    fingerprint: str


def eligible(db, items, spec, bank, incident):
    """Filter out staff-only decisions before ranking and bind the exact publication event."""
    pool, reason = evidence_preview.eligible_pool(db, items, spec, bank, incident)
    if reason != "eligible":
        return None
    allowed = {}
    for item, entry in pool.items():
        approval = source_registry.latest(db, item)
        release = publication(db, item, approval, entry.evidence)
        if release and release["enabled"]:
            allowed[item] = Released(entry, release["change"], release["fingerprint"])
    return allowed if f"{spec.source}:{spec.locator}" in allowed else None


def answer(search, issue, language, snapshot):
    """Take two fresh snapshots. No database or conversation lock spans retrieval."""
    spec = SPECS[issue]
    before = snapshot(spec)
    if not before:
        return None
    try:
        ranks = evidence_preview.retrieve(search, spec, {k: v.entry for k, v in before.items()})
    except (ImportError, OSError, RuntimeError, ValueError):
        return None
    if not ranks or ranks.get("hybrid_rank") != 1 or snapshot(spec) != before:
        return None
    key = f"{spec.source}:{spec.locator}"
    release = before[key]
    copy = content(key, release.entry.evidence)
    if not copy or digest(copy) != release.fingerprint:
        return None
    message, follow_up = copy["wording"][language]
    return {"message": message, "follow_up": follow_up, "citation": copy["citation"]}
