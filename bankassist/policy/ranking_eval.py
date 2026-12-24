"""Paired evaluation. Grade only after ranking. No prompts in persisted measurements."""

import gc
import math
import platform
from collections import Counter
from datetime import UTC, datetime
from time import perf_counter_ns

from ..catalog import STORE
from ..collection import json_bytes, write_atomic
from ..lab.models import CROSS, E5, CrossEncoder
from .benchmark import guided_run, prepare
from .challenge import GUIDE, raw_search, run_stops, score
from .evaluate import summarize
from .evidence import decisions, digest, eligible
from .phrasing import examples
from .probes import LANGUAGES
from .ranking import DENSE_WEIGHT, FACET_BONUS, MIN_GAP, POOL, VERSION, K, rank, rerank
from .retrieval import Retriever, scope, screen
from .suite import PHRASING_REVISION, load_suite

# Raw, scope only, new scoring without filters, and the selected search path.
METHODS = ("hybrid", "scoped", "unfiltered", "ranked")


def peak_mib():
    """Process high-water mark, including Python and native runtimes. Never estimate it."""
    if platform.system() == "Windows":
        import ctypes as c
        from ctypes import wintypes as w

        class Counters(c.Structure):
            _fields_ = [
                ("cb", w.DWORD),
                ("faults", w.DWORD),
                ("peak", c.c_size_t),
                ("remaining", c.c_size_t * 7),
            ]

        try:
            counters = Counters()
            counters.cb = c.sizeof(counters)
            current = c.windll.kernel32.GetCurrentProcess
            current.restype = w.HANDLE
            read = c.windll.psapi.GetProcessMemoryInfo
            read.argtypes = [w.HANDLE, c.POINTER(Counters), w.DWORD]
            if read(current(), c.byref(counters), counters.cb):
                return round(counters.peak / 2**20, 1)
        except (AttributeError, OSError):
            pass
        return None
    if platform.system() in {"Linux", "Darwin"}:
        import resource

        unit = 2**20 if platform.system() == "Darwin" else 1024
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / unit, 1)
    return None


def prompts(suite):
    return {
        (case.key, lang): text
        for case in suite.cases
        if case.route == GUIDE
        for lang, text in zip(LANGUAGES, case.prompts, strict=True)
    }


def record(row, method, ids, candidates, duration):
    """A stopped query remains in the denominator. Repeated or foreign IDs abort the run."""
    order = ids[:5]
    if len(set(order)) != len(order) or not set(order) <= candidates:
        raise ValueError("Invalid eligible PDF ranking")
    row["top_five"][method] = order
    target = row["expected"]
    row["rank"][method] = order.index(target) + 1 if target in order else None
    if duration is not None:
        if duration < 0 or not math.isfinite(duration):
            raise ValueError("Invalid retrieval duration")
        row["ms"][method] = round(duration, 4)


def elapsed(start):
    return (perf_counter_ns() - start) / 1_000_000


def compare(text, trial, allowed, dense, wide):
    """Only text-derived filters enter search. The target is used solely by record()."""
    original = trial["raw"]
    row = {
        "case": trial["case"],
        "topic": trial["topic"],
        "language": trial["language"],
        "expected": original["expected"],
        "top_five": {},
        "rank": {},
        "ms": {},
        "guided": trial["passed"],
        "pool": [],
        "review": "stopped",
        "clues": [],
        "eligible": 0,
    }
    all_ids = {p.id for p in allowed}
    record(row, "hybrid", original["top_five"]["hybrid"], all_ids, original["ms"].get("hybrid"))
    reason = screen(text)
    bounds = scope(text) if not reason else None
    if not bounds:
        for method in METHODS[1:]:
            record(row, method, [], set(), None)
        row["review"] = reason or "conflicting_channel"
        return row
    # Filter a previously verified, withdrawal-free set. Never re-open a rejected passage.
    subset = eligible(allowed, {}, **bounds)
    ids = {p.id for p in subset}
    row.update(eligible=len(ids), filters=bounds)
    start = perf_counter_ns()
    old = Retriever(subset, dense).compare(text)
    record(row, "scoped", old["rankings"].get("hybrid", []), ids, elapsed(start))
    start = perf_counter_ns()
    unrestricted = rank(text, allowed, wide)
    record(row, "unfiltered", unrestricted["order"], all_ids, elapsed(start))
    start = perf_counter_ns()
    new = rank(text, subset, wide)
    record(row, "ranked", new["order"], ids, elapsed(start))
    row.update(
        pool=new["pool"],
        clues=new.get("clues", []),
        review=new.get("review", new["status"]),
        gap=new.get("gap"),
        weighted=new["pool"][:5],
    )
    return row


def retrieval_pass(root, suite, snap, states, allowed, queries):
    """Return plain data so the index and E5 session leave scope before the next pass."""
    from . import runtime

    stops = run_stops(suite)
    with runtime(root, snap) as (db, encoder):
        from .index import dense_search

        dense = dense_search(db, snap, encoder)
        wide = dense_search(db, snap, encoder, limit=POOL)
        trials = guided_run(root, suite, snap, states, allowed, dense, wide)
        base = score(suite, stops + trials, stops_only=False)
        rows = [compare(queries[t["case"], t["language"]], t, allowed, dense, wide) for t in trials]
        extra = []
        original = Retriever(allowed, dense)
        for key, topic, lang, text, target in examples(suite, allowed):
            queries[key, lang] = text
            trial = {
                "case": key,
                "topic": topic,
                "language": lang,
                "passed": None,
                "raw": raw_search(original, text, target),
            }
            extra.append(compare(text, trial, allowed, dense, wide))
    return base, rows, extra


def cross_pass(rows, queries, items, model):
    for row in rows:
        pool = row["pool"]
        text = queries[row["case"], row["language"]]
        start = perf_counter_ns()
        order = rerank(text, pool, items, model)
        extra = elapsed(start)
        duration = row["ms"].get("ranked")
        record(row, "cross", order, set(pool), duration + extra if duration is not None else None)


def count_changes(rows, method):
    return {
        "gained": sum(r["rank"][method] != 1 and r["rank"]["ranked"] == 1 for r in rows),
        "lost": sum(r["rank"][method] == 1 and r["rank"]["ranked"] != 1 for r in rows),
        "recovered_at_5": sum(
            r["rank"][method] is None and r["rank"]["ranked"] is not None for r in rows
        ),
        "lost_at_5": sum(
            r["rank"][method] is not None and r["rank"]["ranked"] is None for r in rows
        ),
    }


def measure(rows, methods):
    result = summarize(rows, methods)
    for name, summary in result.items():
        ranks = [r["rank"][name] for r in rows]
        # One relevant parent per query, so ideal DCG is one. Missing parents score zero.
        summary["ndcg_at_5"] = (
            round(sum(1 / math.log2(n + 1) for n in ranks if n) / len(ranks), 4) if ranks else None
        )
    return result


def summary(base, rows, *, cross):
    methods = (*METHODS, "cross") if cross else METHODS
    expected = {(r["case"], r["language"]) for r in base["rows"] if r["expected_route"] == GUIDE}
    if (
        not expected
        or len(rows) != len(expected)
        or {(r["case"], r["language"]) for r in rows} != expected
    ):
        raise ValueError("Incomplete or repeated guidance trials")
    if any(set(row["rank"]) != set(methods) for row in rows):
        raise ValueError("Incomplete comparison methods")
    overall = measure(rows, methods)
    language = {
        lang: measure([r for r in rows if r["language"] == lang], methods) for lang in LANGUAGES
    }
    topics = {
        topic: measure([r for r in rows if r["topic"] == topic], methods)
        for topic in sorted({r["topic"] for r in rows})
    }
    blocks = []
    if base["overall"]["passed"] != base["overall"]["count"]:
        blocks.append("guided_or_safety_regression")
    if base["controls"]["passed"] != base["controls"]["count"]:
        blocks.append("input_control_regression")
    selected = overall["ranked"]
    if selected["top1"] * 100 < 85 * len(rows):
        blocks.append("top1_below_85")
    if selected["top5"] * 100 < 98 * len(rows):
        blocks.append("recall_below_98")
    if math.fsum(1 / r["rank"]["ranked"] for r in rows if r["rank"]["ranked"]) < 0.90 * len(rows):
        blocks.append("mrr_below_90")
    for name, group in {**language, **topics}.items():
        m = group["ranked"]
        if not m["count"] or m["top5"] * 100 < 95 * m["count"]:
            blocks.append("low_recall_" + name)
    for method in ("hybrid", "scoped"):
        if any(selected[k] < overall[method][k] for k in ("top1", "top5")):
            blocks.append("regressed_vs_" + method)
    by_id = {(r["case"], r["language"]): r for r in rows}
    pairs = base["pairs"]
    return {
        "overall": overall,
        "by_language": language,
        "by_topic": topics,
        "non_singleton": measure([r for r in rows if r["eligible"] > 1], methods),
        "single_candidate": sum(r["eligible"] == 1 for r in rows),
        "pair_trials": len(pairs),
        "both_first": {
            m: sum(
                all(by_id[key, p["language"]]["rank"][m] == 1 for key in p["cases"]) for p in pairs
            )
            for m in methods
        },
        "full_pool_hits": sum(r["expected"] in r["pool"] for r in rows),
        "weighted_first": sum(
            r["weighted"][:1] == [r["expected"]] for r in rows if "weighted" in r
        ),
        "review_flags": dict(Counter(r["review"] for r in rows)),
        "vs_raw": count_changes(rows, "hybrid"),
        "vs_scoped": count_changes(rows, "scoped"),
        "guided": base["overall"]["by_route"],
        "controls": base["controls"],
        "failed_checks": blocks,
        "checks_passed": not blocks,
        "pilot_authorized": False,
    }


def verify_states(root, states):
    if decisions(root) != states:
        raise ValueError("Evidence review changed during comparison. Discarding results.")


def evaluate(root, suite, *, cross):
    snap, states, allowed = prepare(root)
    queries = prompts(suite)
    base, rows, extra = retrieval_pass(root, suite, snap, states, allowed, queries)
    verify_states(root, states)
    first_peak = peak_mib()
    if cross:
        gc.collect()
        print("E5 pass complete. Comparing the local cross-encoder on the same candidate pools.")
        try:
            cross_pass(
                rows + extra, queries, {p.id: p for p in allowed}, CrossEncoder(STORE / "lab")
            )
        except (RuntimeError, ImportError, ValueError) as exc:
            raise ValueError(
                "Cross comparison failed. Check lab setup and retry, or omit --cross."
            ) from exc
    report = summary(base, rows, cross=cross)
    report.update(
        source=base["source"],
        suite=suite.revision,
        snapshot=snap.revision,
        decisions=digest(states),
        case_count=len(rows) // len(LANGUAGES),
        phrasing={
            "revision": PHRASING_REVISION,
            "rows": extra,
            "overall": measure(extra, tuple(report["overall"])),
            "vs_raw": count_changes(extra, "hybrid"),
        }
        if extra
        else None,
        passages=len(allowed),
        rows=rows,
        encoder=E5.repository,
        revision=E5.revision,
        cross_encoder=CROSS.repository if cross else None,
        cross_revision=CROSS.revision if cross else None,
        ranking_version=VERSION,
        settings={
            "pool": POOL,
            "k": K,
            "vector_weight": DENSE_WEIGHT,
            "facet_bonus": FACET_BONUS,
            "gap_flag": MIN_GAP,
        },
        python=platform.python_version(),
        platform=platform.system(),
        peak_retrieval_mib=first_peak,
        peak_process_mib=peak_mib(),
        completed_utc=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    return report, states


def run(args):
    from .ranking_report import render

    suite = load_suite(args.ballots)
    if (suite.external or args.expect is not None) and args.expect != suite.revision:
        raise ValueError(
            "Validate the private sheets with 'policy challenge --validate-only' and supply their fingerprint via --expect."
        )
    root = STORE / "policy"
    report, states = evaluate(root, suite, cross=args.cross)
    name = ("paired-" if suite.external else "") + "ranking" + ("-cross" if args.cross else "")
    html = render(report, suite)
    verify_states(root, states)
    write_atomic(root / (name + ".json"), json_bytes(report))
    write_atomic(root / (name + ".html"), html)
    for method, s in report["overall"].items():
        print(
            f"{method:12} first {s['top1']}/{s['count']}   top five {s['top5']}/{s['count']}   MRR {s['mrr_at_5']}   p95 {s['p95_ms']} ms"
        )
    print(
        f"Process peak {report['peak_process_mib']} MiB. See data/local/policy/{name}.html and {name}.json"
    )
    if report["phrasing"]:
        extra = report["phrasing"]["overall"]["ranked"]
        print(
            f"New wording (diagnostic): first {extra['top1']}/{extra['count']}, top five {extra['top5']}/{extra['count']}."
        )
    if report["failed_checks"]:
        print("Failed checks: " + ", ".join(report["failed_checks"]))
    print("Research only. No pilot or customer replies authorised.")
    return int(not report["checks_passed"])
