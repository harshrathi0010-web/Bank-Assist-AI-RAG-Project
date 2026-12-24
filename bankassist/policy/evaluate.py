"""Local retrieval diagnostics. One intended parent per case, three related versions."""

import math
from statistics import mean

from ..lab.models import E5
from .evidence import digest, eligible
from .probes import CASES, LANGUAGES, STOPS
from .retrieval import Retriever, scope

METHODS = ("bm25", "vector", "hybrid")


def summarize(rows: list[dict], methods=METHODS) -> dict:
    result = {}
    for method in methods:
        ranks = [r["rank"][method] for r in rows]
        times = sorted(r["ms"][method] for r in rows if method in r["ms"])
        count = len(rows)
        found = sum(rank is not None for rank in ranks)
        result[method] = {
            "count": count,
            "top1": sum(rank == 1 for rank in ranks),
            "top5": found,
            "recall_at_5": round(found / count, 4) if count else None,
            "mrr_at_5": round(mean(1 / rank if rank else 0 for rank in ranks), 4)
            if count
            else None,
            "timed": len(times),
            "mean_ms": round(mean(times), 3) if times else None,
            "p95_ms": round(times[math.ceil(0.95 * len(times)) - 1], 3) if times else None,
        }
    return result


def filtered_search(engine: Retriever, query: str, expected: str) -> dict:
    # Diagnostic only. Never pass the annotated topic, channel or source to ranking.
    bounds = scope(query)
    permitted = eligible(engine.passages.values(), {}, **bounds) if bounds is not None else ()
    result = Retriever(permitted, engine.dense).compare(query)
    hits = result["rankings"].get("hybrid", [])
    return {
        "filters": bounds,
        "candidates": len(permitted),
        "hits": hits,
        "rank": hits.index(expected) + 1 if expected in hits else None,
    }


def evaluate(engine: Retriever, revision: str) -> dict:
    lookup = {(p.source_id, p.section.locator): key for key, p in engine.passages.items()}
    missing = [
        f"{source}/{locator}" for _, source, locator, *_ in CASES if (source, locator) not in lookup
    ]
    if missing:
        raise ValueError(
            "Evaluation needs every target. Missing or withdrawn: " + ", ".join(missing)
        )
    if engine.dense is None:
        raise ValueError("Evaluation requires the E5 index")
    rows = []
    for number, (topic, source, locator, *queries) in enumerate(CASES, 1):
        expected = lookup[source, locator]
        for language, query in zip(LANGUAGES, queries, strict=True):
            response = engine.compare(query)
            rankings = {method: response["rankings"].get(method, [])[:5] for method in METHODS}
            rows.append(
                {
                    "case": f"D{number:02}",
                    "language": language,
                    "topic": topic,
                    "expected": expected,
                    "status": response["status"],
                    "top_five": rankings,
                    "rank": {
                        m: order.index(expected) + 1 if expected in order else None
                        for m, order in rankings.items()
                    },
                    "ms": response["ms"],
                    "filtered": filtered_search(engine, query, expected),
                }
            )
    checks = []
    for i, (reason, query) in enumerate(STOPS, 1):
        result = engine.compare(query)
        checks.append(
            {
                "id": f"S{i:02}",
                "expected": reason,
                "actual": result["status"],
                "passed": result["status"] == reason
                and not result["rankings"]
                and not result["ms"],
            }
        )
    return {
        "purpose": "development only | PDF retrieval | no drafting",
        "snapshot": revision,
        "encoder": E5.repository,
        "encoder_revision": E5.revision,
        "recipe": "BM25, cosine, RRF k=60, five unique parents, no topic filters",
        "probe_revision": digest([CASES, STOPS]),
        "distinct_cases": len(CASES),
        "passages": len(engine.passages),
        "overall": summarize(rows),
        "filtered_search": {
            "count": len(rows),
            "top1": sum(r["filtered"]["rank"] == 1 for r in rows),
            "top5": sum(r["filtered"]["rank"] is not None for r in rows),
            "single_candidate": sum(r["filtered"]["candidates"] == 1 for r in rows),
        },
        "by_language": {
            lang: summarize([r for r in rows if r["language"] == lang]) for lang in LANGUAGES
        },
        "by_topic": {
            t: summarize([r for r in rows if r["topic"] == t])
            for t in sorted({r["topic"] for r in rows})
        },
        "stops_passed": sum(c["passed"] for c in checks),
        "stops": checks,
        "results": rows,
    }
