"""Present an extractive answer for internal review from one validated passage."""

import re

from ..passages import Passage
from .evidence import channel_of, citation, fingerprint
from .lookup import REQUESTS, EvidenceMatch
from .questions import LABELS, LANGUAGES

_REVIEW = (
    "{goal} · Check {source} against the case, the applicable dates and all conditions before using it.",
    "{goal} · उपयोग से पहले {source} में मामले, लागू तारीखों और सभी शर्तों की जाँच करें।",
    "{goal} · Pehle {source} mein case, lagu dates aur saari shartein check karein.",
)


def present(hit: EvidenceMatch, intent: str, language: str, *, checked_only: bool) -> dict:
    """Rebuild the citation and review text from the same immutable extraction."""
    spec = REQUESTS[intent]
    if not isinstance(hit, EvidenceMatch) or not isinstance(hit.passage, Passage):
        raise ValueError("Missing passage")
    p = hit.passage
    section = p.section
    if (
        p.publisher != "RBI"
        or (p.source_id, section.locator) != (spec.source, spec.locator)
        or p.id != f"{p.source_id}:{p.sha256}:{section.locator}"
        or not re.fullmatch(r"[a-f0-9]{64}", p.sha256)
        or spec.topic not in section.topics
        or channel_of(p) != spec.channel
        or p.review_status != "candidate"
        or not isinstance(hit.snapshot, str)
        or not re.fullmatch(r"[a-f0-9]{64}", hit.snapshot)
        or hit.revision != fingerprint(p)
        or hit.extraction not in ("checked", "unchecked")
        or (checked_only and hit.extraction != "checked")
        or type(hit.rank) is not int
        or not 1 <= hit.rank <= 5
        or not section.text.strip()
        or not section.pages
        or any(page < 1 for page in section.pages + section.context_pages)
        or bool(section.context.strip()) != bool(section.context_pages)
        or (p.source_id == "S1" and not section.context_pages)
    ):
        raise ValueError("Incompatible research evidence")

    ref = citation(p, {hit.revision: hit.extraction})
    i = LANGUAGES.index(language)
    note = _REVIEW[i].format(goal=LABELS[intent][i], source=f"{p.source_id} · {section.locator}")
    return {
        "citation": {**ref, "snapshot": hit.snapshot, "rank": hit.rank},
        "review": {
            "audience": "internal",
            "customer_ready": False,
            "note": note,
            "passage_id": p.id,
            "fingerprint": hit.revision,
            "text": section.text,
            "conditions": section.context,
        },
    }
