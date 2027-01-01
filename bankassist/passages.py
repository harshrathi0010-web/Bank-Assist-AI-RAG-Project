"""Prepare local research passages from a verified, native Phase 1 extraction."""

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pypdf.errors import PyPdfError

from .catalog import STORE, Source
from .collection import extract, json_bytes, verify, write_atomic
from .layouts import LAYOUTS, SectionText

INDEX = "passages.json"


class Passage(BaseModel):
    """One searchable unit and the evidence needed to inspect it."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    source_id: str
    sha256: str
    publisher: str
    title: str
    edition: str
    url: str
    scope_note: str
    review_status: Literal["candidate"]
    section: SectionText
    # Neither the responsible bank nor a policy effective date can be inferred
    # from an RBI publication date.
    bank: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None


class Corpus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal[1]
    catalog_hash: str
    native_hashes: dict[str, str]
    skipped: dict[str, str]
    rejected: dict[str, str]
    passages: tuple[Passage, ...]


def _catalog_hash(sources: tuple[Source, ...]) -> str:
    data = b"".join(json_bytes(s.model_dump()) for s in sources)
    return hashlib.sha256(data).hexdigest()


class VerifiedPages:
    """Remember exact native bytes produced by this process for each reviewed layout."""

    def __init__(self):
        self._verified: dict[str, tuple[Source, bytes]] = {}

    def read(self, source: Source, folder: Path) -> tuple[bytes, list[dict]]:
        # Always verify the PDF against the pinned digest, even on a repeat scan.
        raw = (folder / "original.pdf").read_bytes()
        verify(source, raw)
        native = (folder / "pages-native.jsonl").read_bytes()
        if self._verified.get(source.id) == (source, native):
            return native, [json.loads(line) for line in native.splitlines()]
        records = extract(source, raw)
        if native != b"".join(json_bytes(row) for row in records):
            raise ValueError("Native pages differ from the verified PDF. Run collect again")
        # Bound memory independently of PDF size. Larger sources still work uncached.
        if source.id in LAYOUTS and len(native) <= 2 * 1024 * 1024:
            self._verified[source.id] = (source, native)
        return native, records


def _prepare_source(
    source: Source, folder: Path, verified: VerifiedPages
) -> tuple[str, list[Passage]]:
    revision, required, parse = LAYOUTS[source.id]
    if source.sha256 != revision:
        raise ValueError("Changed source revision requires a new layout review")
    native, records = verified.read(source, folder)
    pages = {
        row["page"]: row["text"]
        for row in records
        if row["page"] in required and row["method"] == "embedded"
    }
    if set(pages) != set(required):
        raise ValueError("Missing text or scan awaiting review")

    passages = []
    for section in parse(pages):
        if not set(section.topics).issubset(source.topics):
            raise ValueError("Section topics disagree with the catalog")
        passages.append(
            Passage(
                id=f"{source.id}:{revision}:{section.locator}",
                source_id=source.id,
                sha256=revision,
                publisher=source.publisher,
                title=source.title,
                edition=source.edition,
                url=source.url,
                scope_note=source.scope_note,
                review_status=source.review_status,
                section=section,
            )
        )
    if not passages or len({p.id for p in passages}) != len(passages):
        raise ValueError("Missing or duplicate passages")
    return hashlib.sha256(native).hexdigest(), passages


def read_corpus(
    sources: tuple[Source, ...], store: Path = STORE, verified: VerifiedPages | None = None
) -> Corpus:
    """Reconstruct the corpus from pinned PDFs without trusting a prior index."""
    verified = verified or VerifiedPages()
    skipped, rejected, hashes = {}, {}, {}
    passages = []
    for source in sources:
        if not source.sha256:
            skipped[source.id] = "Reference only"
            continue
        if source.id not in LAYOUTS:
            skipped[source.id] = "No reviewed layout"
            continue
        folder = store / source.id / source.sha256
        if not folder.exists():
            skipped[source.id] = "Not collected locally"
            continue
        try:
            digest, sections = _prepare_source(source, folder, verified)
        except (OSError, ValueError, PyPdfError) as exc:
            rejected[source.id] = str(exc)
            continue
        hashes[source.id] = digest
        passages.extend(sections)

    return Corpus(
        version=1,
        catalog_hash=_catalog_hash(sources),
        native_hashes=hashes,
        skipped=skipped,
        rejected=rejected,
        passages=tuple(passages),
    )


def prepare(sources: tuple[Source, ...], store: Path = STORE) -> Corpus:
    """Replace the complete snapshot even on partial failure. Never append stale rows."""
    corpus = read_corpus(sources, store)
    payload = corpus.model_dump(mode="json")
    # Catch accidental local edits as well as incomplete writes.
    checksum = hashlib.sha256(json_bytes(payload)).hexdigest()
    write_atomic(store / INDEX, json_bytes({"checksum": checksum, "corpus": payload}))
    return corpus


def load_passages(sources: tuple[Source, ...], store: Path = STORE) -> tuple[Passage, ...]:
    """Reject stale snapshots rather than silently using a different revision."""
    try:
        data = json.loads((store / INDEX).read_bytes())
        payload = data["corpus"]
        if hashlib.sha256(json_bytes(payload)).hexdigest() != data["checksum"]:
            raise ValueError("Changed index")
        corpus = Corpus.model_validate(payload)
        if corpus.catalog_hash != _catalog_hash(sources) or not corpus.passages:
            raise ValueError("Stale or empty index")
        for source in sources:
            if source.id not in corpus.native_hashes:
                continue
            if source.id not in LAYOUTS or source.sha256 != LAYOUTS[source.id][0]:
                raise ValueError("Unsupported layout revision")
            folder = store / source.id / source.sha256
            verify(source, (folder / "original.pdf").read_bytes())
            native = (folder / "pages-native.jsonl").read_bytes()
            if hashlib.sha256(native).hexdigest() != corpus.native_hashes[source.id]:
                raise ValueError("Changed extraction")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(
            "Missing, empty, stale or invalid passages. Run collect and prepare."
        ) from exc
    return corpus.passages
