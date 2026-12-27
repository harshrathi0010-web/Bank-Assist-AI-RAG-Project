"""Pair searches on identical eligible evidence. Only the grader sees expected IDs."""

import math
from collections import Counter, defaultdict
from time import perf_counter_ns

from .evidence import eligible
from .probes import LANGUAGES
from .ranking import rank
from .ranking_eval import elapsed, measure, record
from .retrieval import scope, screen

METHODS = ("ranked", "trial")


def paired(text, allowed, dense, *, intent_aware=False):
    """Run one E5 lookup. Both rankers must request the exact same query and IDs."""
    stop = screen(text)
    bounds = scope(text) if not stop else None
    subset = eligible(allowed, {}, **bounds) if bounds else ()
    ids = {p.id for p in subset}
    if not subset:
        return {
            "eligible": 0,
            "stop": stop or ("insufficient_evidence" if bounds else "conflicting_channel"),
            "rankings": {},
            "ms": {},
        }
    start = perf_counter_ns()
    vectors = dense(text, ids.copy())
    vector_ms = elapsed(start)
    if not vectors:
        raise ValueError("Missing dense evidence for eligible audit query")

    def shared(query, keys):
        if query != text or keys != ids:
            raise ValueError("Search inputs differ between audit methods")
        return vectors.copy()

    rankings = {}
    times = {}
    for method in METHODS:
        start = perf_counter_ns()
        result = rank(
            text,
            subset,
            shared,
            trial=method == "trial" and not intent_aware,
            intent_aware=method == "trial" and intent_aware,
        )
        times[method] = vector_ms + elapsed(start)
        if result["status"] != "research_only" or not result["order"]:
            raise ValueError("Incomplete paired search")
        rankings[method] = result
    return {"eligible": len(ids), "stop": None, "rankings": rankings, "ms": times}


def grade(result, key, topic, language, target, parents):
    row = {
        "case": key,
        "topic": topic,
        "language": language,
        "expected": target,
        "eligible": result["eligible"],
        "stop": result["stop"],
        "ms": {},
        "top_five": {},
        "rank": {},
        "clues": {},
        "review": {},
    }
    if target not in parents:
        raise ValueError("Ineligible target in audit")
    for method in METHODS:
        run = result["rankings"].get(method, {})
        row["clues"][method] = run.get("clues", [])
        row["review"][method] = run.get("review", "stopped")
        record(row, method, run.get("order", []), parents, result["ms"].get(method))
    old, new = (row["rank"][m] for m in METHODS)
    if row["stop"]:
        outcome = "stopped"
    elif new == old == 1:
        outcome = "kept_first"
    elif new == 1:
        outcome = "gained_first"
    elif old == 1:
        outcome = "lost_first"
    elif not new:
        outcome = "outside_five"
    else:
        outcome = "below_first"
    row["outcome"] = outcome
    return row


def group(rows):
    metrics = measure(rows, METHODS)
    return {
        "metrics": metrics,
        "changes": dict(Counter(r["outcome"] for r in rows)),
        "lost_at_five": sum(
            r["rank"]["ranked"] is not None and r["rank"]["trial"] is None for r in rows
        ),
        "stops": dict(Counter(r["stop"] for r in rows if r["stop"])),
    }


def summarize_pairs(rows, expected):
    """Check completeness before computing any numbers, including the all-languages result."""
    cases = defaultdict(list)
    for row in rows:
        cases[row["case"]].append(row)
    if not expected or set(cases) != set(expected):
        raise ValueError("Incomplete audit case set")
    for key, variants in cases.items():
        if (
            len(variants) != len(LANGUAGES)
            or {r["language"] for r in variants} != set(LANGUAGES)
            or {(r["topic"], r["expected"]) for r in variants} != {expected[key]}
        ):
            raise ValueError("Missing, repeated or inconsistent audit variants")
    return {
        **group(rows),
        "scenarios": len(cases),
        "all_languages_first": {
            m: sum(all(r["rank"][m] == 1 for r in variants) for variants in cases.values())
            for m in METHODS
        },
        "by_language": {
            lang: group([r for r in rows if r["language"] == lang]) for lang in LANGUAGES
        },
        "by_topic": {
            topic: group([r for r in rows if r["topic"] == topic])
            for topic in sorted({r["topic"] for r in rows})
        },
        "rows": rows,
    }


def below_targets(part):
    """Use counts instead of rounded proportions near a boundary."""
    metric = part["metrics"]["trial"]
    warnings = []
    if 100 * metric["top1"] < 85 * metric["count"]:
        warnings.append("first_below_85")
    if 100 * metric["top5"] < 98 * metric["count"]:
        warnings.append("recall_below_98")
    if (
        math.fsum(1 / r["rank"]["trial"] for r in part["rows"] if r["rank"]["trial"])
        < 0.9 * metric["count"]
    ):
        warnings.append("mrr_below_90")
    return warnings


def checks(guided, main, extra, probes):
    """Engineering regression checks. No score authorises a bank pilot."""
    failures = []
    if guided["overall"]["passed"] != guided["overall"]["count"]:
        failures.append("guided_mismatch")
    if guided["overall"]["errors"].get("missed_urgent"):
        failures.append("missed_urgent")
    if guided["controls"]["passed"] != guided["controls"]["count"]:
        failures.append("control_failure")
    failures.extend(below_targets(main))
    for name, part in {**main["by_language"], **main["by_topic"]}.items():
        metric = part["metrics"]["trial"]
        if not metric["count"] or 100 * metric["top5"] < 95 * metric["count"]:
            failures.append("low_recall_" + name)
    for name, part in (("main", main), ("development", extra), ("probes", probes)):
        if part and (part["changes"].get("lost_first") or part["lost_at_five"]):
            failures.append(name + "_lost_hits")
    return failures
