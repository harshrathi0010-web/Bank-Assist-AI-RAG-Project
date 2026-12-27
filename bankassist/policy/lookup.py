"""Constrain discovery by confirmed facts. A locator is a compatibility check, never an answer."""

from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock
from typing import Literal

from ..catalog import STORE, Topic, read_catalog
from ..passages import Passage, read_corpus
from .evidence import decisions, eligible, fingerprint, snapshot
from .ranking import POOL, rank


@dataclass(frozen=True)
class EvidenceMatch:
    """Internal lookup result. Never deserialize a match supplied by the browser."""

    passage: Passage
    snapshot: str
    revision: str
    extraction: Literal["checked", "unchecked"]
    rank: int


@dataclass(frozen=True)
class Request:
    topic: Topic
    query: str
    source: str
    locator: str
    channel: str | None = None


# No complaint strings, account details, dates or labelled test prompts reach E5.
REQUESTS = {
    "upi-person": Request(
        "upi", "UPI funds transfer beneficiary account not credited", "S1", "4(a)", "upi-person"
    ),
    "upi-merchant": Request(
        "upi", "UPI merchant payment without confirmation", "S1", "4(b)", "upi-merchant"
    ),
    "card-pos": Request(
        "cards",
        "Card present at point of sale merchant without confirmation",
        "S1",
        "2(b)",
        "card-pos",
    ),
    "card-online": Request(
        "cards", "Online card purchase without merchant confirmation", "S1", "2(c)", "card-online"
    ),
    "card-transfer": Request(
        "cards", "Card to card transfer beneficiary not credited", "S1", "2(a)", "card-transfer"
    ),
    "failure": Request("atm", "ATM account debited cash not dispensed", "S1", "1(a)"),
    "timing": Request("atm", "ATM time limit to recredit after failed withdrawal", "S9", "Q20"),
    "compensation": Request("atm", "ATM compensation for delay in recredit", "S9", "Q21"),
    "complaint": Request("atm", "ATM failed transaction lodge a complaint", "S9", "Q18"),
    "contact": Request("atm", "ATM complaint contact numbers", "S9", "Q19"),
    "escalate": Request("atm", "ATM reversal complaint unresolved not satisfied", "S9", "Q22"),
    "address": Request("kyc", "KYC periodic update address declaration", "S8", "Q24"),
    "unchanged": Request("kyc", "Periodic KYC update declaration no change", "S8", "Q24"),
    "receipt": Request("kyc", "KYC acknowledgement after submitting documents", "S8", "Q26"),
}

# Local Qdrant is single-writer. Never queue urgent or clarification work on this lock.
_INDEX = Lock()


def make_lookup(root, snap, dense):
    """Share the same live eligibility checks across intake and offline evaluation."""

    def search(intent: str, *, checked_only=False) -> EvidenceMatch | None:
        spec = REQUESTS[intent]
        states = decisions(root)
        allowed = eligible(
            snap.passages,
            states,
            topic=spec.topic,
            channel=spec.channel,
            checked_only=checked_only,
        )
        # Compatibility with confirmed facts is mandatory at every rank.
        result = rank(spec.query, allowed, dense, topic=spec.topic)
        items = {p.id: p for p in allowed}
        for position, key in enumerate(result["order"], 1):
            p = items[key]
            if (p.publisher, p.source_id, p.section.locator) != (
                "RBI",
                spec.source,
                spec.locator,
            ):
                continue
            if decisions(root) != states:
                raise ValueError("Review changed during lookup")
            revision = fingerprint(p)
            return EvidenceMatch(
                p, snap.revision, revision, states.get(revision, "unchecked"), position
            )
        return None

    return search


@contextmanager
def research_session():
    """One verified snapshot for a single desk request or a whole offline test run."""
    from . import runtime
    from .index import dense_search

    root = STORE / "policy"
    if not _INDEX.acquire(blocking=False):
        raise RuntimeError("Research index busy")
    try:
        corpus = read_corpus(read_catalog(), STORE)
        if corpus.rejected:
            raise ValueError("PDF verification failed")
        snap = snapshot(corpus.passages)
        with runtime(root, snap) as (db, encoder):
            yield make_lookup(root, snap, dense_search(db, snap, encoder, limit=POOL))
    finally:
        _INDEX.release()


def locate(intent: str, *, checked_only: bool = False) -> EvidenceMatch | None:
    with research_session() as search:
        return search(intent, checked_only=checked_only)
