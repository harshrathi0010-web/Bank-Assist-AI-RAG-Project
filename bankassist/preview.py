"""Local literal phrase lookup for reviewing PDFs before RAG indexing."""

import json
from collections.abc import Iterator
from pathlib import Path

from .catalog import STORE, Source


def page_matches(
    sources: tuple[Source, ...],
    phrase: str,
    store: Path = STORE,
    *,
    ocr: bool = False,
) -> Iterator[dict]:
    """Read just the requested extraction mode and active revision. Never call a model."""
    term = " ".join(phrase.split()).casefold()
    if not term:
        raise ValueError("Provide a non-empty phrase")
    mode = "ocr" if ocr else "native"
    for source in sources:
        if not source.sha256:
            continue
        path = store / source.id / source.sha256 / f"pages-{mode}.jsonl"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8") as file:
            for line in file:
                row = json.loads(line)
                if row["source_id"] != source.id or row["sha256"] != source.sha256:
                    raise ValueError(f"Snapshot mismatch for {source.id}. Rebuild the extraction.")
                text = " ".join(row["text"].split())
                pos = text.casefold().find(term)
                if pos != -1:
                    yield {
                        "id": source.id,
                        "page": row["page"],
                        "method": row["method"],
                        "excerpt": text[max(0, pos - 50) : pos + len(term) + 65],
                    }
