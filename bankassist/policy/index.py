"""A separate, versioned local Qdrant store. No document text or user input in payloads."""

import math

from qdrant_client import QdrantClient, models

from ..lab.models import Encoder
from .evidence import DIMENSION, Snapshot


def name(s: Snapshot) -> str:
    return "pdf_" + s.revision


def metadata(s: Snapshot, i: int) -> dict:
    chunk = s.chunks[i]
    return {
        "kind": "research_pdf",
        "revision": s.revision,
        "parent": chunk.parent,
        "part": chunk.part,
    }


def verify(db: QdrantClient, s: Snapshot) -> None:
    if not db.collection_exists(name(s)):
        raise ValueError("Missing or stale PDF index. Run 'policy build'.")
    config = db.get_collection(name(s)).config.params.vectors
    if (
        not isinstance(config, models.VectorParams)
        or config.size != DIMENSION
        or config.distance != models.Distance.COSINE
    ):
        raise ValueError("Invalid PDF index configuration")
    rows, more = db.scroll(name(s), limit=len(s.chunks) + 1, with_payload=True, with_vectors=True)
    if more is not None or {r.id for r in rows} != set(range(len(s.chunks))):
        raise ValueError("Unexpected PDF point set")
    for row in rows:
        if row.payload != metadata(s, row.id):
            raise ValueError("Unexpected PDF point metadata")
        vector = row.vector
        if (
            not isinstance(vector, list)
            or len(vector) != DIMENSION
            or not math.isclose(math.hypot(*vector), 1.0, abs_tol=1e-4)
        ):
            raise ValueError("Invalid PDF vector")


def build(db: QdrantClient, s: Snapshot, encoder: Encoder) -> None:
    if db.collection_exists(name(s)):
        verify(db, s)
        return
    # One complete batch for the small pinned set. The encoder refuses silent truncation.
    vectors = encoder.embed([c.text for c in s.chunks], query=False)
    points = [
        models.PointStruct(id=i, vector=v, payload=metadata(s, i))
        for i, v in zip(range(len(s.chunks)), vectors, strict=True)
    ]
    db.create_collection(
        name(s), vectors_config=models.VectorParams(size=DIMENSION, distance=models.Distance.COSINE)
    )
    try:
        db.upsert(name(s), points=points, wait=True)
        verify(db, s)
    except Exception:
        # Only remove the brand-new, incomplete collection on failure.
        db.delete_collection(name(s))
        raise


def nearest(
    db: QdrantClient, s: Snapshot, allowed: set[str], vector: list[float], *, limit: int = 5
) -> list[str]:
    if not 1 <= limit <= 10:
        raise ValueError("Use a PDF candidate limit between 1 and 10")
    if not allowed:
        return []
    filters = models.Filter(
        must=[
            models.FieldCondition(key="kind", match=models.MatchValue(value="research_pdf")),
            models.FieldCondition(key="revision", match=models.MatchValue(value=s.revision)),
            models.FieldCondition(key="parent", match=models.MatchAny(any=sorted(allowed))),
        ]
    )
    rows = db.query_points(
        name(s),
        query=vector,
        query_filter=filters,
        with_payload=True,
        limit=len(s.chunks),
    ).points
    # Retrieve all 15 points on this tiny corpus. The strongest chunk represents
    # its parent. A second hit on S3 must not consume a second citation slot.
    best = {}
    for row in rows:
        if row.payload != metadata(s, row.id) or row.payload["parent"] not in allowed:
            raise ValueError("Ineligible PDF result")
        if not math.isfinite(row.score):
            raise ValueError("Non-finite PDF similarity")
        key = row.payload["parent"]
        best[key] = max(row.score, best.get(key, -math.inf))
    if set(best) != allowed:
        raise ValueError("Incomplete PDF search results")
    return sorted(best, key=lambda k: (-best[k], k))[:limit]


def dense_search(db, snap: Snapshot, encoder: Encoder, *, limit: int = 5):
    """Bind the same checked PDF index to a five-hit control or a wider candidate pool."""

    def dense(query: str, ids: set[str]) -> list[str]:
        return nearest(db, snap, ids, encoder.embed([query], query=True)[0], limit=limit)

    return dense
