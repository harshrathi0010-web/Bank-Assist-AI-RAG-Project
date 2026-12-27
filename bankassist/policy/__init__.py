"""Local research commands for verified PDFs. Independent from the training desk."""

import argparse
import json
from contextlib import contextmanager
from pathlib import Path
from typing import get_args

from ..catalog import STORE, Topic, read_catalog
from ..collection import json_bytes, write_atomic
from ..passages import read_corpus
from .evidence import CHANNELS, citation, decisions, eligible, fingerprint, record, snapshot
from .retrieval import Retriever, scope, screen, stopped


def register_challenge(actions):
    cmd = actions.add_parser("challenge", help="Run the Phase 4C multilingual regression suite")
    mode = cmd.add_mutually_exclusive_group()
    mode.add_argument("--stops-only", action="store_true", help="Skip all PDF and model work")
    mode.add_argument(
        "--validate-only", action="store_true", help="Verify labels and print the suite fingerprint"
    )
    cmd.add_argument(
        "--ballots",
        type=Path,
        nargs=2,
        metavar=("A", "B"),
        help="Two separately reviewed fictional case sheets",
    )
    cmd.add_argument(
        "--expect", help="Frozen suite fingerprint, required when scoring external sheets"
    )


def register(commands) -> None:
    parser = commands.add_parser(
        "policy", help="Research real PDF citations with fictional queries"
    )
    actions = parser.add_subparsers(dest="action", required=True)
    register_challenge(actions)
    audit = actions.add_parser(
        "audit", help="Compare frozen 4D and trial ranking on the same questions"
    )
    audit.add_argument(
        "--intent", action="store_true", help="Compare Phase 4D with the 5C intent trial"
    )
    mode = audit.add_mutually_exclusive_group()
    mode.add_argument("--kit", action="store_true", help="Create a blank local reviewer sheet")
    mode.add_argument(
        "--freeze",
        action="store_true",
        help="Validate private ballots and print the experiment fingerprint",
    )
    mode.add_argument("--expect", help="Recorded private experiment fingerprint")
    audit.add_argument("--ballots", type=Path, nargs=2, metavar=("A", "B"))
    audit.add_argument("--resolve", type=Path, help="Adjudications for all disputed labels")
    compare = actions.add_parser(
        "evaluate-ranking", help="Compare Phase 4C search with the CPU ranking pipeline"
    )
    compare.add_argument(
        "--cross", action="store_true", help="Run a second, optional cross-encoder pass"
    )
    compare.add_argument(
        "--ballots",
        type=Path,
        nargs=2,
        metavar=("A", "B"),
        help="Agreed private fictional case sheets",
    )
    compare.add_argument("--expect", help="Frozen fingerprint required for --ballots")
    intake = actions.add_parser(
        "intake", help="Read a fictional complaint from stdin and ask for facts"
    )
    intake.add_argument("--language", choices=("en", "hi", "hinglish"), default="en")
    intake.add_argument(
        "--urgent", action="store_true", help="Skip normal intake and show the fixed message"
    )
    intake.add_argument("--checked-only", action="store_true")
    intake.add_argument(
        "--answer",
        action="append",
        default=[],
        metavar="FIELD=CODE",
        help="One controlled fact, repeat to confirm more",
    )
    actions.add_parser(
        "evaluate-intake", help="Replay scripted conversations against the PDF index"
    )
    actions.add_parser("build", help="Verify local PDFs and index with the cached E5 model")
    search = actions.add_parser("search", help="Find PDF candidates, never generate advice")
    search.add_argument("query", help="Fictional text only. Your shell may keep command history.")
    search.add_argument("--topic", choices=get_args(Topic))
    search.add_argument(
        "--channel",
        choices=sorted(CHANNELS.values()),
        help="Restrict to a confirmed payment channel",
    )
    search.add_argument(
        "--method",
        choices=("bm25", "vector", "hybrid", "ranked", "trial", "intent"),
        default="ranked",
    )
    search.add_argument(
        "--explain",
        action="store_true",
        help="Show rank contributions for ranked, trial or intent hits",
    )
    search.add_argument("--limit", type=int, choices=range(1, 6), default=3)
    search.add_argument(
        "--checked-only", action="store_true", help="Only locally checked extractions"
    )
    review = actions.add_parser("review", help="Inspect a transcription or record a local check")
    review.add_argument("source", help="Source ID, e.g. S1")
    review.add_argument("locator", help="Row or FAQ, e.g. '4(a)'")
    review.add_argument("--record", choices=("checked", "withdrawn"))
    review.add_argument("--fingerprint", help="Exact extraction fingerprint from inspection")
    actions.add_parser("evaluate", help="Compare three methods on development probes")


@contextmanager
def runtime(root, snap, *, build=False):
    try:
        from ..lab.index import local_index
        from ..lab.models import Encoder
        from . import index

        with local_index(root) as db:
            if not build:
                index.verify(db, snap)
            encoder = Encoder(STORE / "lab")
            if build:
                index.build(db, snap, encoder)
            yield db, encoder
    except ImportError as exc:
        raise ValueError("Install requirements-lab.txt for E5 and Qdrant.") from exc
    except RuntimeError as exc:
        raise ValueError(
            "Cannot open the local PDF index. Close other policy commands and retry."
        ) from exc


def show(data: dict) -> None:
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def review(args, root, snap, states) -> None:
    item = next(
        (
            p
            for p in snap.passages
            if (p.source_id, p.section.locator) == (args.source, args.locator)
        ),
        None,
    )
    if item is None:
        raise ValueError("Unknown source or locator in this PDF snapshot")
    if bool(args.record) != bool(args.fingerprint):
        raise ValueError("Supply both --record and --fingerprint, or neither to inspect.")
    if args.record:
        record(root, item, args.fingerprint, args.record)
        states = decisions(root)
    show(
        {
            "status": "extraction_only",
            "citation": citation(item, states),
            "fingerprint": fingerprint(item),
            "text": item.section.text,
            "shared_conditions": item.section.context,
        }
    )


def measure(root, engine, snap, states) -> int:
    from .evaluate import evaluate
    from .report import render

    report = evaluate(engine, snap.revision)
    if decisions(root) != states:
        raise ValueError("Review decisions changed during evaluation. Run it again.")
    html = render(report)
    write_atomic(root / "evaluation.json", json_bytes(report))
    write_atomic(root / "evaluation.html", html)
    show(
        {
            k: report[k]
            for k in ("purpose", "distinct_cases", "overall", "filtered_search", "stops_passed")
        }
    )
    print(
        f"Stops: {report['stops_passed']}/{len(report['stops'])}. See data/local/policy/evaluation.html and evaluation.json"
    )
    return int(report["stops_passed"] != len(report["stops"]))


def read_intake(args):
    import sys

    from pydantic import ValidationError

    from .complaints import Complaint, assess

    if args.urgent:
        return assess(Complaint(urgent=True, language=args.language))
    facts = {}
    for answer in args.answer:
        key, sep, value = answer.partition("=")
        if not sep or key in facts:
            raise ValueError("Use each --answer FIELD=CODE once.")
        facts[key] = value
    if sys.stdin.isatty():
        print("Fictional complaint only. No identifiers or secrets.", file=sys.stderr)
    text = sys.stdin.readline(503).rstrip("\r\n")
    try:
        message = Complaint(
            text=text, language=args.language, facts=facts, checked_only=args.checked_only
        )
    except ValidationError:
        raise ValueError("Check the selected facts and the 500-character limit.") from None
    return assess(message)


def run(args: argparse.Namespace) -> int:
    if args.action == "audit":
        from . import audit

        return audit.run(args)
    if args.action == "evaluate-ranking":
        from . import ranking_eval

        return ranking_eval.run(args)
    if args.action == "challenge":
        from . import benchmark

        return benchmark.run(args)
    if args.action == "intake":
        show(read_intake(args))
        return 0
    if args.action == "evaluate-intake":
        from .dialogues import exercise
        from .lookup import research_session
        from .practice import render_practice

        try:
            with research_session() as lookup:
                report = exercise(lookup)
                lesson = render_practice(lookup, report)
        except (ImportError, RuntimeError) as exc:
            raise ValueError(
                "PDF search unavailable. Check lab packages and policy build."
            ) from exc
        write_atomic(STORE / "policy" / "intake.json", json_bytes(report))
        write_atomic(STORE / "policy" / "intake-lesson.html", lesson)
        show({k: v for k, v in report.items() if k not in {"results", "checks"}})
        print("Open data/local/policy/intake-lesson.html to practise the UPI flow.")
        return int(
            report["matched"] != report["conversations"]
            or report["stopped"] != report["stop_count"]
        )
    filters = {}
    if args.action == "search":
        if args.explain and args.method not in ("ranked", "trial", "intent"):
            raise ValueError("--explain requires ranked, trial or intent search")
        reason = screen(args.query)
        if reason:
            show(stopped(reason))
            return 0
        bounds = scope(args.query, args.topic, args.channel)
        if bounds is None:
            show(stopped("conflicting_channel"))
            return 0
        filters = {**bounds, "checked_only": args.checked_only}
    root = STORE / "policy"
    corpus = read_corpus(read_catalog(), STORE)
    if corpus.rejected:
        raise ValueError(
            "PDF verification failed. Check 'prepare' for: " + ", ".join(corpus.rejected)
        )
    snap = snapshot(corpus.passages)
    states = decisions(root)
    if args.action == "build":
        with runtime(root, snap, build=True):
            show(
                {
                    "status": "research_only",
                    "snapshot": snap.revision,
                    "sources": list(corpus.native_hashes),
                    "skipped": corpus.skipped,
                    "passages": len(snap.passages),
                    "vectors": len(snap.chunks),
                }
            )
        return 0
    if args.action == "review":
        review(args, root, snap, states)
        return 0

    evaluation = args.action == "evaluate"
    allowed = eligible(snap.passages, states, **filters)
    if not allowed:
        if evaluation:
            raise ValueError("No eligible evidence to evaluate")
        show(stopped("insufficient_evidence"))
        return 0
    details = {}
    if not evaluation and args.method == "bm25":
        result = Retriever(allowed, None).compare(args.query)
    else:
        with runtime(root, snap) as (db, encoder):
            from .index import dense_search
            from .ranking import POOL, rank

            wide = not evaluation and args.method in ("ranked", "trial", "intent")

            dense = dense_search(db, snap, encoder, limit=POOL if wide else 5)
            if evaluation:
                return measure(root, Retriever(allowed, dense), snap, states)
            if wide:
                ranked = rank(
                    args.query,
                    allowed,
                    dense,
                    topic=filters["topic"],
                    trial=args.method == "trial",
                    intent_aware=args.method == "intent",
                    explain=args.explain,
                )
                result = {"rankings": {args.method: ranked["order"]}}
                details = {
                    "ranking": {k: ranked.get(k) for k in ("review", "clues", "gap")},
                    "pool_size": len(ranked["pool"]),
                }
                if args.explain:
                    details["expansion"] = ranked.get("expansion", "")
                    details["trace"] = ranked.get("trace", [])[: args.limit]
            else:
                result = Retriever(allowed, dense).compare(args.query)
    selected = result["rankings"][args.method][: args.limit]
    by_id = {p.id: p for p in allowed}
    # A separate terminal may have withdrawn a passage during model startup.
    if decisions(root) != states:
        raise ValueError("Review decisions changed during search. Run it again.")
    show(
        {
            "status": "research_only" if selected else "insufficient_evidence",
            "snapshot": snap.revision,
            "method": args.method,
            **details,
            "filters": filters,
            "hits": [citation(by_id[key], states) for key in selected],
        }
    )
    return 0
