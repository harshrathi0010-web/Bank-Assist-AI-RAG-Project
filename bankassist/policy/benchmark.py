"""Phase 4C command. A completed report is a local regression result only."""

import argparse
import json
import platform
from datetime import UTC, datetime
from pathlib import Path

from ..catalog import STORE, read_catalog
from ..collection import json_bytes, write_atomic
from ..lab.models import E5
from ..passages import read_corpus
from .challenge import run_guides, run_stops, score
from .evidence import decisions, digest, eligible, snapshot
from .lookup import make_lookup
from .probes import LANGUAGES
from .ranking import POOL
from .retrieval import Retriever
from .suite import Suite, load_suite


def guided_run(root, suite, snap, states, allowed, dense, wide):
    """Share the same guided decisions and unfiltered control across both evaluations."""
    engine = Retriever(allowed, dense)
    lookup = make_lookup(root, snap, wide)
    return run_guides(suite, engine, lookup, snap.revision, states)


def prepare(root):
    corpus = read_corpus(read_catalog(), STORE)
    if corpus.rejected:
        raise ValueError("PDF verification failed. No scores published.")
    snap = snapshot(corpus.passages)
    states = decisions(root)
    allowed = eligible(snap.passages, states)
    return snap, states, allowed


def full_run(root: Path, suite: Suite, trials: list) -> dict:
    from . import runtime

    snap, states, allowed = prepare(root)
    with runtime(root, snap) as (db, encoder):
        from .index import dense_search

        dense = dense_search(db, snap, encoder)
        wide = dense_search(db, snap, encoder, limit=POOL)
        trials.extend(guided_run(root, suite, snap, states, allowed, dense, wide))
    report = score(suite, trials, stops_only=False)
    report.update(
        {
            "snapshot": snap.revision,
            "decisions": digest(states),
            "passages": len(allowed),
            "encoder": E5.repository,
            "encoder_revision": E5.revision,
            "recipe": "BM25 / E5 cosine / reciprocal rank fusion k=60, five parents, no topic hints",
        }
    )
    return report


def render(report: dict, suite: Suite) -> bytes:
    # Never embed external review sheets or sensitive-input probes in an export.
    questions = (
        {}
        if suite.external
        else {case.key: dict(zip(LANGUAGES, case.prompts, strict=True)) for case in suite.cases}
    )
    data = json.dumps(
        {"report": report, "questions": questions}, ensure_ascii=False, separators=(",", ":")
    )
    template = Path(__file__).with_name("challenge.html").read_text(encoding="utf-8")
    return template.replace("__PAYLOAD__", data.replace("<", r"\u003c")).encode()


def run(args: argparse.Namespace) -> int:
    suite = load_suite(args.ballots)
    if args.expect is not None and args.expect != suite.revision:
        raise ValueError("The suite fingerprint differs from the frozen version.")
    if args.validate_only:
        print(f"Validated {len(suite.cases)} scenarios. Suite SHA-256 {suite.revision}")
        return 0
    if suite.external and not args.expect:
        raise ValueError("Freeze the reviewer files with --validate-only, then provide --expect.")
    root = STORE / "policy"
    trials = run_stops(suite)
    if args.stops_only:
        report = score(suite, trials, stops_only=True)
    else:
        report = full_run(root, suite, trials)
    report.update(
        {
            "completed_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "python": platform.python_version(),
            "platform": platform.system(),
            "bank": None,
            "llm": False,
            "load_test": False,
            "claims_reviewed": None,
            "human_review": None,
            "cost_per_approved_case": None,
        }
    )
    prefix = "paired" if suite.external else "challenge"
    name = prefix + ("-stops" if args.stops_only else "")
    html = render(report, suite)
    if not args.stops_only and digest(decisions(root)) != report["decisions"]:
        raise ValueError("Evidence decisions changed. Discarding this evaluation.")
    write_atomic(root / (name + ".html"), html)
    write_atomic(root / (name + ".json"), json_bytes(report))
    summary = report["overall"]
    print(
        f"Guided {summary['passed']}/{summary['count']}. All languages correct for {summary['cases_matched']}/{summary['cases']} scenarios."
    )
    controls = report["controls"]
    print(f"Extra controls {controls['passed']}/{controls['count']}.")
    for lang, values in report["by_language"].items():
        urgent = values["by_route"]["urgent"]
        raw = values["raw"]["hybrid"]
        search = (
            f"hybrid top 1 {raw['top1']}/{raw['count']}, top 5 {raw['top5']}/{raw['count']}"
            if raw["count"]
            else "retrieval skipped"
        )
        print(f"{lang}: urgent {urgent['passed']}/{urgent['count']}, {search}")
    print(f"See data/local/policy/{name}.html and {name}.json")
    if report["blockers"]:
        print("Failed checks: " + ", ".join(report["blockers"]))
    print("Regression only. Pilot approval withheld.")
    return int(not report["checks_passed"])
