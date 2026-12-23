"""PDF-derived research units and local decisions about extraction quality."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from ..collection import json_bytes, write_atomic
from ..lab.models import E5
from ..passages import Passage

Decision = Literal["checked", "withdrawn"]
Fingerprint = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
DECISIONS = TypeAdapter(dict[Fingerprint, Decision])
DIMENSION = 384

# S1 row metadata from the supported layout. A confirmed channel is an
# optional operator constraint. The evaluation does not pass these labels.
CHANNELS = {
    "2(a)": "card-transfer",
    "2(b)": "card-pos",
    "2(c)": "card-online",
    "4(a)": "upi-person",
    "4(b)": "upi-merchant",
}


def channel_of(p: Passage) -> str | None:
    return CHANNELS.get(p.section.locator) if p.source_id == "S1" else None


def digest(value) -> str:
    return hashlib.sha256(json_bytes(value)).hexdigest()


def fingerprint(passage: Passage) -> str:
    # Bind the check to the extraction, citation and shared conditions, even if
    # the PDF itself stays the same after a parser change.
    return digest(passage.model_dump(mode="json"))


def decisions(root: Path) -> dict[str, Decision]:
    path = root / "reviews.json"
    if not path.exists():
        return {}
    try:
        return DECISIONS.validate_json(path.read_bytes())
    except ValueError as exc:
        raise ValueError("Invalid extraction decisions. Check the local reviews file.") from exc


def record(root: Path, passage: Passage, revision: str, decision: Decision) -> None:
    if revision != fingerprint(passage):
        raise ValueError("Inspect this exact extraction again before recording a decision.")
    states = decisions(root)
    states[revision] = decision
    write_atomic(root / "reviews.json", json_bytes(DECISIONS.validate_python(states)))


def eligible(
    passages, states, *, checked_only=False, topic=None, channel=None
) -> tuple[Passage, ...]:
    allowed = {"checked"} if checked_only else {"checked", "unchecked"}
    return tuple(
        p
        for p in passages
        if states.get(fingerprint(p), "unchecked") in allowed
        and (topic is None or topic in p.section.topics)
        and (channel is None or channel_of(p) == channel)
    )


def citation(p: Passage, states: dict) -> dict:
    section = p.section
    return {
        "source": p.source_id,
        "locator": section.locator,
        "pages": section.pages,
        "context_pages": section.context_pages,
        "heading": section.heading,
        "channel": channel_of(p),
        "publisher": p.publisher,
        "edition": p.edition,
        "url": f"{p.url}#page={section.pages[0]}",
        "context_urls": [f"{p.url}#page={page}" for page in section.context_pages],
        "id": p.id,
        "scope_note": p.scope_note,
        "extraction": states.get(fingerprint(p), "unchecked"),
        "review_status": p.review_status,
    }


@dataclass(frozen=True)
class Chunk:
    parent: str
    part: int
    text: str


def split(p: Passage) -> list[Chunk]:
    """Keep the entire row/FAQ. Only S3 exceeds E5's limit for these pinned layouts."""
    section = p.section
    bodies = [section.text]
    if p.source_id == "S3" and section.locator == "advisory":
        before, marker, after = section.text.partition("Do’s")
        if not before.strip() or not marker or "Don’ts" not in after or marker in after:
            raise ValueError("Review S3 advisory boundaries before indexing")
        bodies = [before.strip(), marker + after]
    heading = " ".join((*section.topics, section.heading))
    return [Chunk(p.id, i, f"{heading} {body}") for i, body in enumerate(bodies, 1)]


@dataclass(frozen=True)
class Snapshot:
    revision: str
    passages: tuple[Passage, ...]
    chunks: tuple[Chunk, ...]


def snapshot(passages: tuple[Passage, ...]) -> Snapshot:
    if not passages or len({p.id for p in passages}) != len(passages):
        raise ValueError("Need unique PDF passages. Run 'collect' first.")
    chunks = tuple(c for p in passages for c in split(p))
    revision = digest(
        {
            "model": E5.revision,
            "recipe": "e5-passage-mean-unit-cosine-v1",
            "passages": [fingerprint(p) for p in passages],
            "chunks": [(c.parent, c.part, c.text) for c in chunks],
        }
    )
    return Snapshot(revision, passages, chunks)
