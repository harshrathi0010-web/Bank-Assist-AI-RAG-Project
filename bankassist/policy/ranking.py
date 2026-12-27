"""Bounded evidence ranking. Scores are ordering signals, never probabilities."""

import math
from collections.abc import Callable

from ..passages import Passage
from ..search import BM25
from .retrieval import scope, screen
from .vocabulary import concepts, expand, facets

POOL = 10
K = 8
DENSE_WEIGHT = 0.65
FACET_BONUS = 0.40
MIN_GAP = 0.04
VERSION = "pdf-ranking-1"


def weights(ordered: list[str]) -> dict[str, float]:
    """Give rank one a weight of one and missing entries a weight of zero."""
    return {key: (K + 1) / (K + position) for position, key in enumerate(ordered, 1)}


def rank(
    query: str,
    passages: tuple[Passage, ...],
    dense: Callable,
    *,
    topic: str | None = None,
    trial: bool = False,
    intent_aware: bool = False,
    explain: bool = False,
) -> dict:
    """Rank an already eligible set. Never widen its scope or resolve facts."""
    stop = screen(query)
    if stop or not passages:
        return {"status": stop or "insufficient_evidence", "order": [], "pool": []}
    bounds = scope(query, topic)
    if bounds is None:
        return {"status": "conflicting_channel", "order": [], "pool": []}
    items = {p.id: p for p in passages}
    if len(items) != len(passages):
        raise ValueError("Duplicate PDF parent")
    if intent_aware:
        from .intent import intent_concepts

        clues = intent_concepts(query, bounds["topic"])
    elif trial:
        from .trial import trial_concepts

        clues = trial_concepts(query, bounds["topic"])
    else:
        clues = concepts(query, bounds["topic"])
    words = BM25(passages).candidates(expand(query, clues), limit=POOL)
    lexical = [hit.passage.id for hit in words]
    vectors = dense(query, set(items))
    if len(set(vectors)) != len(vectors) or not set(vectors) <= items.keys():
        raise ValueError("Invalid dense candidate set")
    vectors = vectors[:POOL]
    if not vectors:
        return {"status": "insufficient_evidence", "order": [], "pool": []}
    sparse, dense_votes = weights(lexical), weights(vectors)
    # The cross-encoder can inspect any candidate in the union's first ten.
    scores = {
        key: DENSE_WEIGHT * dense_votes.get(key, 0) + (1 - DENSE_WEIGHT) * sparse.get(key, 0)
        for key in sparse.keys() | dense_votes.keys()
    }
    pool = sorted(scores, key=lambda key: (-scores[key], -dense_votes.get(key, 0), key))[:POOL]
    matched = {key for key in pool if not facets(items[key]).isdisjoint(clues)}
    scored = {key: scores[key] + FACET_BONUS * (key in matched) for key in pool}
    order = sorted(pool, key=lambda key: (-scored[key], -dense_votes.get(key, 0), key))[:5]
    gap = scored[order[0]] - scored[order[1]] if len(order) > 1 else None
    review = "candidate"
    if not clues:
        review = "no_clear_concept"
    elif order[0] not in matched:
        review = "unmatched_concept"
    elif gap is None:
        review = "single_candidate"
    elif gap < MIN_GAP:
        review = "close_ranks"
    details = {}
    if explain:
        # Return only controlled terms and scores. Never echo the input string.
        details["expansion"] = expand("", clues).strip()
        details["trace"] = [
            {
                "source": items[key].source_id,
                "locator": items[key].section.locator,
                "vector_rank": vectors.index(key) + 1 if key in dense_votes else None,
                "keyword_rank": lexical.index(key) + 1 if key in sparse else None,
                "vector_part": round(DENSE_WEIGHT * dense_votes.get(key, 0), 6),
                "keyword_part": round((1 - DENSE_WEIGHT) * sparse.get(key, 0), 6),
                "concept_bonus": FACET_BONUS if key in matched else 0,
                "total": round(scored[key], 6),
            }
            for key in order
        ]
    return {
        **details,
        "status": "research_only",
        "order": order,
        "pool": pool,
        "clues": list(clues),
        "review": review,
        "gap": round(gap, 5) if gap is not None else None,
        "lexical": lexical,
        "vector": vectors,
        "matched": sorted(matched),
    }


def rerank(query: str, pool: list[str], items: dict[str, Passage], model) -> list[str]:
    """Optional offline comparison on the exact same candidate pool, in small batches."""
    if screen(query) or not pool:
        return []
    if len(pool) > POOL or len(set(pool)) != len(pool) or not set(pool) <= items.keys():
        raise ValueError("Invalid reranking pool")
    if len(pool) == 1:
        return pool.copy()
    # A heading and bounded lead provide search cues. Cite the original full parent only.
    texts = []
    for key in pool:
        section = items[key].section
        texts.append(" ".join((*section.topics, section.heading, *section.text.split()[:48])))
    scores = []
    for offset in range(0, len(pool), 2):
        batch = texts[offset : offset + 2]
        values = model.score(query, batch)
        if len(values) != len(batch) or not all(math.isfinite(v) for v in values):
            raise ValueError("Invalid cross-encoder scores")
        scores.extend(values)
    return [key for _, key in sorted(zip(scores, pool, strict=True), key=lambda row: -row[0])][:5]
