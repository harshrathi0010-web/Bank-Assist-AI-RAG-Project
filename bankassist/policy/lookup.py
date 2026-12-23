"""Constrain discovery by confirmed facts. A locator is a compatibility check, never an answer."""

from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock

from ..catalog import STORE, Topic, read_catalog
from ..passages import read_corpus
from .evidence import citation, decisions, eligible, snapshot
from .retrieval import Retriever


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


@contextmanager
def research_session():
    """One verified snapshot for a single desk request or a whole offline test run."""
    from . import runtime
    from .index import nearest

    root = STORE / "policy"
    if not _INDEX.acquire(blocking=False):
        raise RuntimeError("Research index busy")
    try:
        corpus = read_corpus(read_catalog(), STORE)
        if corpus.rejected:
            raise ValueError("PDF verification failed")
        snap = snapshot(corpus.passages)
        with runtime(root, snap) as (db, encoder):

            def dense(query, ids):
                return nearest(db, snap, ids, encoder.embed([query], query=True)[0])

            def search(intent: str, *, checked_only=False):
                spec = REQUESTS[intent]
                states = decisions(root)
                allowed = eligible(
                    snap.passages,
                    states,
                    topic=spec.topic,
                    channel=spec.channel,
                    checked_only=checked_only,
                )
                engine = Retriever(allowed, dense)
                order = engine.compare(spec.query)["rankings"].get("hybrid", [])
                for rank, key in enumerate(order, 1):
                    p = engine.passages[key]
                    if (p.publisher, p.source_id, p.section.locator) != (
                        "RBI",
                        spec.source,
                        spec.locator,
                    ):
                        continue
                    if decisions(root) != states:
                        raise ValueError("Review changed during lookup")
                    return {**citation(p, states), "rank": rank, "snapshot": snap.revision}
                return None

            yield search
    finally:
        _INDEX.release()


def locate(intent: str, *, checked_only: bool = False) -> dict | None:
    with research_session() as search:
        return search(intent, checked_only=checked_only)
