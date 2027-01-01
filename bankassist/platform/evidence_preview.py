"""Staff-only PDF retrieval from an explicitly scoped, confirmed chat ticket."""

import logging
import math
from dataclasses import dataclass
from datetime import date

from fastapi import Depends
from pydantic import ConfigDict, Field

from ..conversation.escalation import PDF_INTENTS
from ..lab.evidence import SNAPSHOT
from ..lab.intake import Language
from ..policy.evidence import Fingerprint, channel_of, split
from ..policy.lookup import REQUESTS, Request
from ..policy.ranking import rank
from . import evidence_draft
from .account_routes import session_key
from .assistance import grams
from .source_registry import Evidence, eligibility, latest
from .store import TrainingBank, fail

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Scope:
    spec: Request
    bank: TrainingBank
    incident: str
    language: Language


@dataclass(frozen=True)
class Approved:
    evidence: Evidence
    version: int
    seq: int
    valid_from: str
    valid_to: str
    review_until: str


def request_for(ticket):
    """Only a fully confirmed domestic debit has a matching research question."""
    if ticket["urgent"] or ticket["authorised"] != "yes" or ticket["debit"] != "yes":
        return None
    if ticket["domestic"] != 1 or not ticket["incident"]:
        return None
    try:
        day = date.fromisoformat(ticket["incident"])
    except (TypeError, ValueError):
        return None
    if day.isoformat() != ticket["incident"] or not date(2026, 1, 1) <= day <= SNAPSHOT:
        return None
    intent = PDF_INTENTS.get(ticket["issue"])
    return REQUESTS.get(intent)


def eligible_pool(db, items, spec, bank, incident):
    return select_pool(items, spec, bank, incident, lambda item: latest(db, item))


def select_pool(items, spec, bank, incident, decision_for):
    """Apply the review and scope gates *before* computing any retrieval scores."""
    allowed = {}
    target = f"{spec.source}:{spec.locator}"
    reason = "unavailable"
    for item, evidence in items.items():
        p = evidence.passage
        if (
            p.publisher != "RBI"
            or spec.topic not in p.section.topics
            or channel_of(p) != spec.channel
            or item != f"{p.source_id}:{p.section.locator}"
        ):
            continue
        event = decision_for(item)
        state = eligibility(evidence, event, bank, incident)
        if item == target:
            reason = state
        if state == "eligible":
            allowed[item] = Approved(
                evidence,
                event["version"],
                event["seq"],
                event["valid_from"],
                event["valid_to"],
                event["review_until"],
            )
    return allowed, reason


def _similarities(search, query, texts):
    if search.mode == "lite":
        target = grams(query)
        norm = math.hypot(*target.values())
        for text in texts:
            grams_in_text = grams(text)
            product = sum(n * grams_in_text[g] for g, n in target.items())
            yield product / (norm * math.hypot(*grams_in_text.values()) or 1)
    else:
        target, vectors = search.review_vectors(query, texts)
        for vector in vectors:
            yield sum(x * y for x, y in zip(target, vector, strict=True))


def retrieve(search, spec, pool):
    """The approved shortlist is small enough for exact cosine search in memory."""
    passages = tuple(entry.evidence.passage for entry in pool.values())

    def dense(query, allowed):
        chunks = [c for p in passages if p.id in allowed for c in split(p)]
        scores = {}
        similarities = _similarities(search, query, [c.text for c in chunks])
        for chunk, value in zip(chunks, similarities, strict=True):
            if not math.isfinite(value):
                raise ValueError("Invalid document vector")
            if value > 0:
                scores[chunk.parent] = max(value, scores.get(chunk.parent, 0))
        return sorted(scores, key=lambda k: (-scores[k], k))

    result = rank(spec.query, passages, dense, topic=spec.topic)
    target = pool[f"{spec.source}:{spec.locator}"].evidence.passage.id
    # Never substitute a neighbouring row or a different remedy. Require
    # both methods to have found the expected row, plus first place in fusion.
    if (
        result["order"][:1] != [target]
        or target not in result["lexical"]
        or target not in result["vector"]
    ):
        return None
    return {
        "method": "BM25 + trigrams" if search.mode == "lite" else "BM25 + E5",
        "eligible": len(pool),
        "keyword_rank": result["lexical"].index(target) + 1,
        "vector_rank": result["vector"].index(target) + 1,
        "hybrid_rank": 1,
    }


def withheld(reason):
    return {"status": "withheld", "reason": reason, "customer_ready": False}


def routes(app, store, access, library, search, version_type, choose, model):
    token = Depends(session_key)

    class DraftRequest(version_type):
        # Pin the displayed evidence. These values grant no rights to the caller.
        model_config = ConfigDict(str_strip_whitespace=False)
        seq: int = Field(ge=1, le=2**31 - 1)
        revision: Fingerprint
        template_only: bool = False

    def current(key, ref, version, items=None):
        actor = access.user(key)
        if actor.role not in ("executive", "admin"):
            fail("Staff only.", 403)
        with store.connect(actor) as db:
            ticket = store.ticket(db, actor, ref, version)
            if ticket["status"] != "In review" or not ticket["assignee"]:
                fail("Start a review on an assigned complaint first.")
            bank = store.training_bank(db, ref)
            spec = request_for(ticket)
            if not bank or not spec:
                return None, {}, "no_confirmed_scope"
            incident = ticket["incident"]
            pool, reason = (
                eligible_pool(db, items, spec, bank, incident) if items is not None else ({}, None)
            )
            return Scope(spec, bank, incident, ticket["language"]), pool, reason

    def review(key, ref, version, pin: DraftRequest | None = None):
        scope, _, reason = current(key, ref, version)
        if scope is None:
            return withheld(reason)
        # No chat/session or database transaction spans PDF parsing or inference.
        items, _ = library.scan()
        before = current(key, ref, version, items)
        checked_scope, pool, reason = before
        if checked_scope != scope:
            return withheld("changed")
        spec = scope.spec
        if reason != "eligible":
            return withheld(reason)
        entry = pool[f"{spec.source}:{spec.locator}"]
        if pin and (pin.seq != entry.seq or pin.revision != entry.evidence.revision):
            return withheld("changed")
        try:
            ranks = retrieve(search, spec, pool)
        except (ImportError, OSError, RuntimeError, ValueError):
            log.warning("Staff PDF retrieval unavailable. Check the selected search setup.")
            return withheld("search_unavailable")
        if not ranks:
            return withheld("no_match")

        # Check both file bytes and database decisions again. A retirement and
        # reapproval of the same bytes has a new sequence and must invalidate this result.
        def unchanged():
            fresh, _ = library.scan()
            return current(key, ref, version, fresh) == before

        if not unchanged():
            return withheld("changed")
        if pin:
            context = evidence_draft.build(spec, scope.language, entry.evidence)
            if context is None:
                return withheld("unsupported_context")
            draft = evidence_draft.compose(
                context,
                None if pin.template_only else choose,
                model,
                scope=("staff-pdf", entry.evidence.revision, entry.seq, scope.bank),
            )
            if pin.template_only:
                draft["qwen_status"] = "manual"
            # A slow CPU model call is another opportunity for revocation.
            if not unchanged():
                return withheld("changed")
            return {
                "status": "draft",
                "customer_ready": False,
                "version": version,
                "seq": entry.seq,
                "revision": entry.evidence.revision,
                "draft": draft,
            }
        return {
            "status": "preview",
            "customer_ready": False,
            "bank": scope.bank,
            "incident": scope.incident,
            "approval": {
                "version": entry.version,
                "seq": entry.seq,
                "valid_from": entry.valid_from,
                "valid_to": entry.valid_to,
                "review_until": entry.review_until,
            },
            "ranking": ranks,
            "evidence": entry.evidence.describe(),
        }

    @app.post("/v1/complaints/{ref}/evidence")
    def evidence(ref: str, form: version_type, key: str = token):
        return review(key, ref, form.version)

    @app.post("/v1/complaints/{ref}/evidence/draft")
    def draft(ref: str, form: DraftRequest, key: str = token):
        return review(key, ref, form.version, form)
