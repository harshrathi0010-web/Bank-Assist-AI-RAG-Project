"""Measure staff draft components separately from HTTP, account access and PDF scanning."""

import platform
from contextlib import closing
from datetime import UTC, datetime
from functools import partial
from threading import Lock
from time import perf_counter_ns

from ..conversation.retrieval import Search
from ..lab import memory, ollama
from ..platform import evidence_draft as draft
from ..policy.evidence import digest
from . import draft_cases as cases
from .metrics import latency, score
from .suite import LANGS


def elapsed(start):
    return round((perf_counter_ns() - start) / 1_000_000, 4)


def variant(answer, expected, language, finding):
    """Return a baseline index only after checking every field that would reach review."""
    if (
        answer.get("language") == language
        and answer.get("finding") == finding
        and answer.get("scope") == cases.DOMESTIC
        and answer.get("text") in expected
    ):
        return expected.index(answer["text"])
    return None


def _alternate(topic, language, report, patterns):
    # A deterministic test of the other permitted choice, never a live model measurement.
    return patterns[1]


def _pair(search, items, events, issue, language, expected, lock):
    key, finding = cases.ROWS[issue]
    row = dict(
        case=f"{issue}/{language}",
        expected=key,
        language=language,
        ok=False,
        template_ms=None,
        qwen=None,
    )
    start = perf_counter_ns()
    actual, ctx, ranks = cases.prepare(
        search, dict(cases.FACTS, issue=issue), language, items, events
    )
    row.update(context_ms=elapsed(start), actual=actual, ranking=ranks)
    if (
        actual != key
        or ctx is None
        or ranks["hybrid_rank"] != 1
        or finding not in items[key].passage.section.text
        or cases.DOMESTIC not in items[key].passage.section.context
    ):
        row["failure"] = "source or evidence"
        return row, None
    start = perf_counter_ns()
    template = draft.compose(ctx, None, lock)
    row["template_ms"] = elapsed(start)
    alternate = draft.compose(ctx, _alternate, lock)
    for i, (answer, status) in enumerate(((template, "disabled"), (alternate, "used"))):
        if answer.get("qwen_status") != status or variant(answer, expected, language, finding) != i:
            row["failure"] = "wording or citation mismatch"
            return row, None
    # Publish only known strings and excerpts. Never store a raw model response.
    row.update(ok=True, finding=finding, scope=cases.DOMESTIC, wording=expected)
    return row, ctx


def _trial(row, ctx, lock):
    counter = {}
    choose = partial(ollama.compose, timings=counter)
    start = perf_counter_ns()
    answer = draft.compose(ctx, choose, lock)
    ms = elapsed(start)
    choice = variant(answer, row["wording"], row["language"], row["finding"])
    status = answer.get("qwen_status")
    if choice is None or status not in {"used", "invalid", "busy", "unavailable"}:
        status = "mismatch"
    if status != "used":
        return dict(status=status, ms=ms, choice=None, server=None)
    return dict(status=status, ms=ms, choice=choice, server=counter)


def _measure_model(pairs, model, lock, progress, *, blocked):
    if model == "off":
        return []
    selected = [(r, c) for r, c in pairs if model == "all" or r["case"] == "atm/hinglish"]
    stop = "blocked" if blocked else None
    for i, (row, ctx) in enumerate(selected, start=1):
        ram = memory.read() if not stop else None
        if ram and ram.available < memory.RESERVE_MIB:
            stop = "low_memory"
        if stop:
            row["qwen"] = dict(status=stop, ms=None, choice=None, server=None)
            continue
        if progress:
            progress(f"Qwen {i}/{len(selected)} · {row['case']}")
        row["qwen"] = _trial(row, ctx, lock)
        # Bound time on an offline or overloaded laptop. Never drop planned cases.
        if row["qwen"]["status"] in ("unavailable", "mismatch"):
            stop = "stopped"
    return [r["qwen"] for r, _ in selected]


def summarize(rows, controls, trials, limit_ms):
    accepted = [r for r in trials if r["status"] == "used"]
    durations = latency([t["ms"] for t in accepted])
    warnings = []
    if not all(r["ok"] for r in rows):
        warnings.append("Unexpected draft or citation")
    if not all(c["ok"] for c in controls):
        warnings.append("A control missed its expected stop")
    if len(accepted) != len(trials):
        warnings.append("Incomplete Qwen sample")
    if limit_ms is not None and (not accepted or durations["p95"] > limit_ms):
        warnings.append("Qwen p95 target missed or unmeasured")
    return {
        "pairs": score(rows, lambda r: r["ok"]),
        "controls": score(controls, lambda c: c["ok"]),
        "accepted": score(trials, lambda t: t["status"] == "used"),
        "changed": score(accepted, lambda t: t["choice"] == 1),
        "context_ms": latency([r["context_ms"] for r in rows if r["ok"]]),
        "template_ms": latency([r["template_ms"] for r in rows if r["ok"]]),
        "qwen_ms": durations,
        "unsuccessful_ms": latency(
            [t["ms"] for t in trials if t["status"] != "used" and t["ms"] is not None]
        ),
        "warnings": warnings,
    }


def evaluate(search="lite", *, pdf=False, model="off", limit_ms=None, progress=None):
    if model not in ("off", "sample", "all") or search not in ("lite", "e5"):
        raise ValueError("Unknown draft evaluation mode.")
    if limit_ms is not None and (type(limit_ms) is not int or limit_ms <= 0 or model == "off"):
        raise ValueError("A positive latency target requires a Qwen trial.")
    baseline = cases.baseline()
    lock = Lock()
    with memory.Monitor() as ram:
        start = perf_counter_ns()
        items = cases.sources(pdf)
        source_ms = elapsed(start)
        revisions = cases.revisions(items)
        events = cases.decisions(items)
        with closing(Search(search)) as engine:
            start = perf_counter_ns()
            engine.prepare()
            setup_ms = elapsed(start)
            pairs = [
                _pair(engine, items, events, issue, lang, baseline[f"{issue}/{lang}"], lock)
                for issue in cases.ROWS
                for lang in LANGS
            ]
            controls = cases.controls(engine)
        # Release the search engine before loading Ollama on small machines.
        rows = [r for r, _ in pairs]
        if len(rows) != 9 or len({c["case"] for c in controls}) != 20 or len(controls) != 20:
            raise ValueError("Incomplete draft evaluation suite.")
        trials = _measure_model(
            pairs, model, lock, progress, blocked=any(not r["ok"] for r in rows + controls)
        )
        if pdf and cases.revisions(cases.sources(True)) != revisions:
            raise ValueError("Local evidence changed during the run. Repeat the check.")
    return dict(
        schema="draft-quality-v1",
        generated=datetime.now(UTC).isoformat(timespec="microseconds"),
        search=search,
        model=model,
        model_name=ollama.MODEL if model != "off" else None,
        max_p95_ms=limit_ms,
        source="verified-pdf" if pdf else "fixture",
        revisions=revisions,
        baseline=digest(baseline),
        source_ms=source_ms,
        setup_ms=setup_ms,
        os=platform.system(),
        python=platform.python_version(),
        memory=ram.summary(),
        summary=summarize(rows, controls, trials, limit_ms),
        rows=rows,
        controls=controls,
    )
