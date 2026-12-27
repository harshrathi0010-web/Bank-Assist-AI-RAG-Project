"""Compare a candidate with the frozen default. No automatic promotion or customer output."""

import platform
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

from ..catalog import STORE
from ..collection import json_bytes, write_atomic
from ..lab.models import E5
from .audit_metrics import below_targets, checks, grade, paired, summarize_pairs
from .ballots import create_kit, reviewed
from .benchmark import guided_run, prepare
from .challenge import run_stops, score
from .evidence import digest
from .phrasing import examples
from .ranking import POOL, VERSION
from .ranking_eval import peak_mib, prompts, verify_states
from .suite import FIRST_TURN_REVISION, PHRASING_REVISION, PROBE_REVISION, load_suite


def software():
    package = Path(__file__).resolve().parents[1]
    code = {
        p.relative_to(package).as_posix(): p.read_text(encoding="utf-8")
        for p in sorted(package.rglob("*.py"))
    }
    versions = {}
    for dep in ("numpy", "onnxruntime", "tokenizers", "qdrant-client", "pypdf", "pydantic"):
        try:
            versions[dep] = metadata.version(dep)
        except metadata.PackageNotFoundError:
            versions[dep] = None
    return {
        "code": digest(code),
        "python": platform.python_version(),
        "os": platform.system(),
        "packages": versions,
        "encoder": E5.repository,
        "revision": E5.revision,
        "baseline": VERSION,
        "trial": "vocabulary-1",
    }


def inputs(args, root):
    if args.ballots:
        suite, agreement = reviewed(args.ballots, args.resolve)
    else:
        suite, agreement = load_suite(), None
    snap, states, allowed = prepare(root)
    manifest = {
        "format": 1,
        "suite": suite.revision,
        "source": "private-paired" if suite.external else "public-development",
        "agreement": agreement,
        "phrasing": None if suite.external else PHRASING_REVISION,
        "probes": None if suite.external else PROBE_REVISION,
        "snapshot": snap.revision,
        "decisions": digest(states),
        "software": software(),
    }
    if args.intent:
        manifest["software"]["trial"] = "intent-5c"
        manifest["first_turn"] = FIRST_TURN_REVISION
    return manifest, suite, snap, states, allowed


def benchmark(root, suite, snap, states, allowed, intent_aware=False):
    from . import runtime

    stops = run_stops(suite)
    questions = prompts(suite)
    parents = {p.id for p in allowed}
    targets = {f"{p.source_id}/{p.section.locator}": p.id for p in allowed}
    expected = {
        case.key: (case.topic, targets.get(case.expected))
        for case in suite.cases
        if case.route == "evidence_review"
    }
    if len(expected) != 120:
        raise ValueError("Unexpected audit case coverage")
    with runtime(root, snap) as (db, encoder):
        from .index import dense_search

        dense = dense_search(db, snap, encoder)
        wide = dense_search(db, snap, encoder, limit=POOL)
        guided = guided_run(root, suite, snap, states, allowed, dense, wide)
        results = score(suite, stops + guided, stops_only=False)
        rows = []
        for (key, language), text in questions.items():
            topic, target = expected[key]
            result = paired(text, allowed, wide, intent_aware=intent_aware)
            rows.append(grade(result, key, topic, language, target, parents))

        def diagnostic(probes):
            if suite.external:
                return None
            extra = examples(suite, allowed, probes=probes)
            targets = {key: (topic, target) for key, topic, _, _, target in extra}
            if len(targets) != (12 if probes else 16):
                raise ValueError("Missing diagnostic scenarios")
            others = [
                grade(
                    paired(text, allowed, wide, intent_aware=intent_aware),
                    key,
                    topic,
                    language,
                    target,
                    parents,
                )
                for key, topic, language, text, target in extra
            ]
            return summarize_pairs(others, targets)

        additional = diagnostic(False)
        probes = diagnostic(True)
    main = summarize_pairs(rows, expected)
    failures = checks(results, main, additional, probes)
    safety = None
    if intent_aware:
        from .first_turn import evaluate

        safety = evaluate()
        if safety["failures"]:
            failures.append("first_turn_failure")
    errors = [
        {k: r[k] for k in ("case", "language", "expected_route", "route", "errors")}
        for r in results["rows"] + results["control_results"]
        if not r["passed"]
    ]
    return {
        "main": main,
        "development": additional,
        "probes": probes,
        "guided": {
            k: results["overall"][k]
            for k in ("count", "passed", "cases", "cases_matched", "by_route", "errors")
        },
        "controls": results["controls"],
        "first_turn": safety,
        "guided_failures": errors,
        "failed_checks": failures,
        "checks_passed": not failures,
        "stress_warnings": below_targets(probes) if probes else [],
        "trial_promoted": False,
        "pilot_authorized": False,
        "independence_verified": False,
        "peak_process_mib": peak_mib(),
        "passages": len(allowed),
    }


def publish(root, report, states):
    from .audit_report import render

    public = report["manifest"]["source"] == "public-development"
    name = "audit" if public else "paired-audit"
    if report.get("first_turn"):
        name = "intent-" + name
    reference = f"audits/{digest(report)}.json"
    page = render(report, reference)
    verify_states(root, states)
    # The HTML is the entry point. Never replace it until its exact JSON is available.
    write_atomic(root / reference, json_bytes(report))
    verify_states(root, states)
    write_atomic(root / (name + ".html"), page)
    return name


def run(args):
    if args.kit:
        if args.ballots or args.resolve:
            raise ValueError("Use --kit alone to create a blank sheet")
        create_kit(STORE)
        return 0
    if args.ballots:
        if not args.freeze and not args.expect:
            raise ValueError("Use --freeze first, then supply its saved fingerprint with --expect")
    elif args.freeze or args.expect is not None or args.resolve:
        raise ValueError("Private options require two --ballots")
    root = STORE / "policy"
    manifest, suite, snap, states, allowed = inputs(args, root)
    revision = digest(manifest)
    if args.freeze:
        info = manifest["agreement"]
        print(
            f"Initial reviewer agreement {info['initial_agreements']}/{info['cases']}. No scoring performed."
        )
        print("Record the experiment fingerprint separately:", revision)
        return 0
    if suite.external and args.expect != revision:
        raise ValueError("Experiment fingerprint mismatch. No scores published.")
    report = benchmark(root, suite, snap, states, allowed, args.intent)
    if inputs(args, root)[0] != manifest:
        raise ValueError("Inputs changed during the audit. Discarding results.")
    report.update(
        manifest=manifest,
        experiment=revision,
        completed_utc=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    name = publish(root, report, states)
    for label, part in (
        ("Main", report["main"]),
        ("Additional development", report["development"]),
        ("Reused stress probes" if args.intent else "New stress probes", report["probes"]),
    ):
        if part:
            old, new = part["metrics"]["ranked"], part["metrics"]["trial"]
            print(
                f"{label} first hits: 4D {old['top1']}/{old['count']}, trial {new['top1']}/{new['count']}. Trial top five {new['top5']}/{new['count']}."
            )
    if report.get("first_turn"):
        safety = report["first_turn"]
        print(
            f"First-turn checks {safety['passed']}/{safety['count']}, urgent {safety['urgent_passed']}/{safety['urgent']}."
        )
    if report["stress_warnings"]:
        print("Stress probes below main targets:", ", ".join(report["stress_warnings"]))
    if report["failed_checks"]:
        print("Failed checks:", ", ".join(report["failed_checks"]))
    print(f"Open data/local/policy/{name}.html. Human review required. Pilot withheld.")
    return int(not report["checks_passed"])
