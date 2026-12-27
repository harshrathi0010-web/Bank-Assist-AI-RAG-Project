"""Phase 5B.2. Compare fixed training workloads without publishing any prompt or model text."""

from collections.abc import Callable
from contextlib import nullcontext
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from statistics import median
from time import perf_counter

from ..collection import json_bytes, write_atomic
from . import memory, ollama, qwen
from .intake import Language

# Use the same three cases for both model passes. The two retrieval passes use all five.
MODEL_CASES = ("atm-debited", "upi-person", "kyc")
Staged = dict[str, tuple[dict, qwen.Wording]]


def _controls(language: Language) -> list[dict]:
    controls = []
    for case in qwen._STOPS:
        row, request = qwen.stage(case, language, qwen._no_search)
        if request is not None or not qwen._matches(row):
            raise ValueError(f"Unexpected control result for {case}. No benchmark written.")
        controls.append(row)
    return controls


def _retrieve_pass(language, retrieve, experiment, *, shared: bool) -> tuple[Staged, dict]:
    staged = {}
    with memory.Monitor() as ram:
        start = perf_counter()
        scope = experiment(rerank=False) if shared else nullcontext()
        # The index and E5 session are scoped to retrieval only. No Ollama call inside.
        with scope as search:
            lookup = search.compare if shared else retrieve
            for case, key in qwen._GUIDES.items():
                row, request = qwen.stage(case, language, lookup)
                if (
                    request is None
                    or row["route"] != "guide"
                    or row["source"] != f"docs/demo-handbook.md#{key.lower()}"
                ):
                    raise ValueError(f"Check the synthetic index and evidence for {case}.")
                staged[case] = (row, request)
        # Drop the reference to the bound search method before ending the measurement.
        del lookup, search
        elapsed = round((perf_counter() - start) * 1000, 3)
    return staged, {"batch_ms": elapsed, "host": ram.summary()}


def _retention(index: int, ram: memory.Monitor) -> str | None:
    """Return a reason to turn reuse off for the rest of this pass."""
    sample = memory.read()
    if sample is None or ram.low is None:
        return "memory_unknown"
    if index == 0 and min(sample.available, ram.low.available) < memory.START_MIB:
        return "low_starting_memory"
    if min(sample.available, ram.low.available) < memory.RESERVE_MIB:
        return "low_headroom"
    return None


def _model_pass(staged: Staged, *, shared: bool) -> tuple[list[dict], dict]:
    rows, times = [], []
    blocked = None
    with memory.Monitor() as ram:
        for i, (case, (baseline, request)) in enumerate(staged.items()):
            # Never extend residency on the final request. If a run is interrupted, the
            # last successful retention request has a short finite lifetime.
            if shared and blocked is None and i < len(staged) - 1:
                blocked = _retention(i, ram)
                if blocked:
                    print(f"Using immediate release for remaining calls ({blocked}).", flush=True)
            retain = shared and not blocked and i < len(staged) - 1
            timing = {}
            choose = partial(ollama.compose, reuse=retain, timings=timing)
            print(f"  {i + 1}/{len(staged)} {case} ...", end=" ", flush=True)
            row = qwen.apply_wording(baseline, request, choose=choose)
            if not qwen._matches(row):
                reason = row.get("fallback_reason", "draft_check_failed")
                raise ValueError(f"{case} failed ({reason}). No new performance result.")
            print(f"{row['model_ms']} ms", flush=True)
            rows.append(row)
            times.append(
                {
                    "case": case,
                    "round_trip_ms": row["model_ms"],
                    "keep_alive": ollama.REUSE_WINDOW if retain else 0,
                    "server": timing,
                }
            )
    return rows, {
        "calls": times,
        "reuse_blocked": blocked,
        "median_ms": median(item["round_trip_ms"] for item in times),
        "followup_median_ms": median(item["round_trip_ms"] for item in times[1:]),
        "host": ram.summary(),
    }


def _measure(
    language: Language, retrieve, experiment, *, reverse: bool, retrieval_only: bool
) -> dict:
    controls = _controls(language)
    order = ("shared", "separate") if reverse else ("separate", "shared")
    results = {name: {} for name in order}
    reference = None
    for name in order:
        print(f"Retrieval · {name} · five guides", flush=True)
        staged, stats = _retrieve_pass(language, retrieve, experiment, shared=name == "shared")
        if reference is not None and staged != reference:
            raise ValueError("Evidence or baseline changed between passes. Results withheld.")
        reference = staged
        results[name]["retrieval"] = stats
        print(f"  {stats['batch_ms']} ms", flush=True)

    changes = []
    if not retrieval_only:
        sample = {name: staged[name] for name in MODEL_CASES}
        first = None
        for name in order:
            print(f"Qwen · {name}", flush=True)
            rows, stats = _model_pass(sample, shared=name == "shared")
            results[name]["model"] = stats
            if first is not None:
                changes = [
                    a["case"] for a, b in zip(first, rows, strict=True) if a["draft"] != b["draft"]
                ]
            first = rows

    return {
        "schema": "bankassist-performance-v1",
        "completed_utc": datetime.now(UTC).isoformat(),
        "language": language,
        "synthetic_only": True,
        "model": None if retrieval_only else ollama.MODEL,
        "order": list(order),
        "controls_passed": len(controls),
        "guides": list(staged),
        "wording_changes": changes,
        "passes": results,
    }


def run(args, retrieve: Callable, experiment: Callable, root: Path) -> int:
    try:
        if args.action == "evaluate-qwen":
            controls = _controls(args.language)
            staged, _ = _retrieve_pass(args.language, retrieve, experiment, shared=True)
            rows, _ = _model_pass(staged, shared=True)
            return qwen.publish(args.language, controls + rows, root, reuse=True)

        report = _measure(
            args.language,
            retrieve,
            experiment,
            reverse=args.reverse,
            retrieval_only=args.retrieval_only,
        )
    except (ImportError, RuntimeError) as exc:
        raise ValueError("Check lab dependencies, the cached E5 model and index access.") from exc
    suffix = "retrieval" if args.retrieval_only else "qwen"
    from .performance_report import dashboard

    extra = "-reverse" if args.reverse else ""
    stem = root / f"performance-{suffix}-{args.language}{extra}"
    page = dashboard(report)
    write_atomic(stem.with_suffix(".json"), json_bytes(report))
    write_atomic(stem.with_suffix(".html"), page)
    print(f"Review data/local/lab/{stem.name}.html and the matching JSON.")
    return 0
