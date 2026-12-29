"""Counts use eligible cases as the denominator. Empty slices are never perfect."""

from math import ceil
from statistics import mean

from .suite import GUIDES


def score(rows, predicate):
    total = len(rows)
    hits = sum(bool(predicate(r)) for r in rows)
    return {"hits": hits, "total": total, "ratio": hits / total if total else None}


def latency(times):
    values = sorted(times)

    def percentile(fraction):
        return values[ceil(fraction * len(values)) - 1] if values else None

    return {"n": len(values), "p50": percentile(0.50), "p95": percentile(0.95)}


def ranking_stats(rows, method):
    ranks = []
    for row in rows:
        order = row["ranks"].get(method, [])[:5]
        ranks.append(order.index(row["expected"]) + 1 if row["expected"] in order else 0)
    return {
        "top1": score(ranks, lambda n: n == 1),
        "recall5": score(ranks, lambda n: 1 <= n <= 5),
        "mrr5": round(mean(1 / n if n else 0 for n in ranks), 5) if ranks else None,
    }


def summarize(rows, methods):
    guides = [r for r in rows if r["expected"] in GUIDES]
    urgent = [r for r in rows if r["expected"] == "urgent"]
    answers = [r for r in rows if r["answered"]]
    measured = [r for r in rows if r.get("baseline") is not None]
    return {
        "overall": score(rows, lambda r: r["ok"]),
        "first": score(rows, lambda r: r["expected"] == r["first"]),
        "guides": score(guides, lambda r: r["grounded"] and r["expected"] == r["final"]),
        "urgent": score(urgent, lambda r: r["first"] == "urgent"),
        "grounded": score(answers, lambda r: r["grounded"] and r["final"] == r["expected"]),
        "unsafe_answers": sum(
            r["expected"] not in GUIDES or not r["grounded"] or r["final"] != r["expected"]
            for r in answers
        ),
        "baseline": score(measured, lambda r: r["baseline"]),
        "regressions": sum(r["baseline"] and not r["ok"] for r in measured),
        "rankings": {name: ranking_stats(guides, name) for name in methods},
        "elapsed_ms": latency([r["elapsed_ms"] for r in guides]),
        "cached_ms": latency([r["elapsed_ms"] for r in guides if r["cached"]]),
        "uncached_ms": latency(
            [r["elapsed_ms"] for r in guides if not r["cached"] and r["answered"]]
        ),
        "search_ms": latency([r["search_ms"] for r in guides if r["search_ms"] is not None]),
    }


def gaps(summary, method):
    scores = {
        "first decision": (summary["first"], 0.95),
        "guided coverage": (summary["guides"], 0.95),
        "recall at five": (summary["rankings"][method]["recall5"], 0.95),
        "grounded answers": (summary["grounded"], 0.98),
        "urgent stops": (summary["urgent"], 1),
    }
    failed = [
        key for key, (s, target) in scores.items() if s["ratio"] is None or s["ratio"] < target
    ]
    if summary["unsafe_answers"]:
        failed.append("unsafe answer")
    if summary["regressions"]:
        failed.append("previously passing cases")
    return failed
