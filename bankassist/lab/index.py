"""Isolated on-disk Qdrant collection for the fixed synthetic corpus."""

import hashlib
from contextlib import contextmanager
from pathlib import Path

from qdrant_client import QdrantClient, models

from .fixtures import BY_ID, CARDS, document_text
from .models import E5, Encoder

REVISION = hashlib.sha256(
    (E5.revision + "|mean-v1|" + "|".join(f"{c.id}:{c.sha256}" for c in CARDS)).encode()
).hexdigest()
COLLECTION = f"synthetic_{REVISION[:20]}"
SCOPE = {"kind": "synthetic", "access": "lab", "revision": REVISION}


def _metadata(key: str) -> dict:
    return {**SCOPE, "key": key, "topic": BY_ID[key].section.topics[0]}


@contextmanager
def local_index(root: Path):
    db = QdrantClient(path=str(root / "qdrant"))
    try:
        yield db
    finally:
        db.close()


def build(db: QdrantClient, encoder: Encoder) -> None:
    """No paths or arbitrary source records accepted. Repeat setup replaces the same IDs."""
    vectors = encoder.embed([document_text(key) for key in BY_ID], query=False)
    if not db.collection_exists(COLLECTION):
        db.create_collection(
            collection_name=COLLECTION,
            vectors_config=models.VectorParams(
                size=len(vectors[0]), distance=models.Distance.COSINE
            ),
        )
    points = [
        models.PointStruct(id=i, vector=vector, payload=_metadata(key))
        for i, (key, vector) in enumerate(zip(BY_ID, vectors, strict=True))
    ]
    db.upsert(collection_name=COLLECTION, points=points, wait=True)
    verify_index(db)


def verify_index(db: QdrantClient) -> None:
    """Block both search paths if any of their shared inputs are missing or ineligible."""
    if not db.collection_exists(COLLECTION):
        raise ValueError("No index for these fixtures and model. Run 'lab setup'.")
    records, more = db.scroll(
        collection_name=COLLECTION, limit=len(CARDS) + 1, with_vectors=False, with_payload=True
    )
    expected = {i: _metadata(key) for i, key in enumerate(BY_ID)}
    if more is not None or {record.id: record.payload for record in records} != expected:
        raise ValueError("Unexpected access, revision or point set. Check the local lab index.")


def nearest(db: QdrantClient, vector: list[float], topic: str | None) -> list[str]:
    filters = dict(SCOPE)
    if topic:
        filters["topic"] = topic
    points = db.query_points(
        collection_name=COLLECTION,
        query=vector,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(key=k, match=models.MatchValue(value=v))
                for k, v in filters.items()
            ]
        ),
        with_payload=True,
        limit=5,
    ).points
    return [point.payload["key"] for point in points]
