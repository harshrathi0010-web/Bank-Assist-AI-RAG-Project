"""Optional local hybrid search. No catalog or banking files are read by this command."""

import argparse
import json
from contextlib import contextmanager
from functools import partial
from http.client import HTTPException
from typing import get_args

from ..catalog import STORE, Topic
from ..collection import json_bytes, write_atomic
from . import intake
from .draft import CASES, review_case
from .ranking import Experiment, describe, stop_reason

ROOT = STORE / "lab"


def register(commands) -> None:
    parser = commands.add_parser("lab", help="Run the optional synthetic multilingual experiment")
    actions = parser.add_subparsers(dest="action", required=True)
    intake.register(actions)
    qwen = actions.add_parser("qwen", help="Compare local Qwen wording on a fictional case")
    qwen.add_argument("case", choices=sorted(CASES))
    qwen.add_argument("--language", choices=get_args(intake.Language), default="en")
    qwen.add_argument("--urgent", action="store_true", help="Skip retrieval and all models")
    qwen.add_argument("--baseline", action="store_true", help="Run without contacting Ollama")
    compare = actions.add_parser("evaluate-qwen", help="Compare five drafts and five control cases")
    compare.add_argument("--language", choices=get_args(intake.Language), default="en")
    compare.add_argument(
        "--reuse", action="store_true", help="Share one E5 session and try brief Qwen reuse"
    )
    bench = actions.add_parser(
        "benchmark-qwen", help="Compare separate and shared local model runs"
    )
    bench.add_argument("--language", choices=get_args(intake.Language), default="en")
    bench.add_argument(
        "--retrieval-only", action="store_true", help="Time E5 offline without Ollama"
    )
    bench.add_argument("--reverse", action="store_true", help="Run the shared treatment first")
    feedback = actions.add_parser("feedback", help="Reopen a saved Qwen run for offline feedback")
    feedback.add_argument("--language", choices=get_args(intake.Language), default="en")
    feedback.add_argument("--reuse", action="store_true", help="Open the shared-session report")
    actions.add_parser("setup", help="Fetch about 271 MB of model assets and index the fixtures")
    actions.add_parser("setup-draft", help="Fetch the optional 139 MB local greeting selector")
    draft = actions.add_parser("draft", help="Prepare a human-review draft for a fictional case")
    draft.add_argument("case", choices=sorted(CASES))
    draft.add_argument("--urgent", action="store_true", help="Bypass all retrieval and models")
    draft.add_argument(
        "--llm", action="store_true", help="Try a local A/B greeting choice for guides"
    )
    attention = actions.add_parser("attention", help="Calculate a small Q/K/V example")
    attention.add_argument(
        "--html",
        action="store_true",
        help="Include real first-layer activations in the offline lesson",
    )
    explain = actions.add_parser("explain", help="Trace a synthetic sentence through E5")
    explain.add_argument(
        "sentence", nargs="?", help="Fictional text only. Defaults to the ATM example."
    )
    explain.add_argument("--column", type=int, default=1, help="One-based coordinate to calculate")
    explain.add_argument("--full", action="store_true", help="Print every coordinate")
    explain.add_argument(
        "--html", action="store_true", help="Export only the three built-in examples"
    )
    search = actions.add_parser("search", help="Compare synthetic passage rankings locally")
    search.add_argument("query", help="Fictional example only. The terminal may save commands.")
    search.add_argument("--topic", choices=get_args(Topic))
    search.add_argument(
        "--rerank", action="store_true", help="Also run the comparison cross-encoder"
    )
    actions.add_parser("evaluate", help="Run multilingual development queries and stop checks")


@contextmanager
def _experiment(*, rerank: bool):
    from . import index
    from .models import CrossEncoder, Encoder

    encoder = Encoder(ROOT)
    reranker = CrossEncoder(ROOT) if rerank else None
    with index.local_index(ROOT) as db:
        index.verify_index(db)

        def dense(query, topic):
            vector = encoder.embed([query], query=True)[0]
            return index.nearest(db, vector, topic)

        yield Experiment(dense, reranker, encoder=encoder)


def _retrieve(query: str) -> dict:
    # Open Qdrant only if the case has cleared the pre-retrieval checks.
    with _experiment(rerank=False) as experiment:
        return experiment.compare(query)


def run(args: argparse.Namespace) -> int:
    if args.action == "benchmark-qwen" or (args.action == "evaluate-qwen" and args.reuse):
        from . import performance

        return performance.run(args, _retrieve, _experiment, ROOT)
    if args.action == "feedback":
        from .qwen import reopen

        return reopen(args.language, ROOT, reuse=args.reuse)
    if args.action in ("qwen", "evaluate-qwen"):
        from . import qwen

        return qwen.run(args, _retrieve, ROOT)
    if args.action == "search":
        reason = stop_reason(args.query)
        if reason:
            print(json.dumps({"status": reason, "rankings": {}, "candidates": []}))
            return 0
    try:
        from .models import CrossEncoder, Encoder

        if args.action == "attention":
            from .attention import example, export

            if args.html:
                export(ROOT)
                print("Open data/local/lab/attention.html in a browser.")
            else:
                print(json.dumps(example(), indent=2))
            return 0

        if args.action == "explain":
            from .lesson import ATM, column_report, export_lesson, trace

            if args.html and (args.sentence is not None or args.full or args.column != 1):
                raise ValueError("Use 'lab explain --html' alone to export the fixed examples.")
            encoder = Encoder(ROOT)
            if args.html:
                export_lesson(encoder, ROOT / "embedding.html")
                print("Open data/local/lab/embedding.html in a browser.")
            else:
                data = trace(encoder, ATM if args.sentence is None else args.sentence)
                print(json.dumps(column_report(data, args.column, args.full), indent=2))
            return 0

        if args.action == "setup-draft":
            from .wording import SMOL

            SMOL.paths(ROOT, download=True)
            print("Optional wording model verified. Use 'lab draft atm-debited --llm'.")
            return 0
        if args.action == "intake":
            from .wording import choose

            form = intake.Intake(
                **{name: getattr(args, name) for name in intake.Intake.model_fields}
            )
            result = intake.assess(form, _retrieve, partial(choose, ROOT) if args.llm else None)
            print(json.dumps(result, indent=2))
            return 0
        if args.action == "evaluate-intake":
            from .intake_eval import evaluate_intake

            with _experiment(rerank=False) as experiment:
                report = evaluate_intake(experiment.compare)
            write_atomic(ROOT / "intake-evaluation.json", json_bytes(report))
            for name, values in report["metrics"].items():
                print(f"{name}: {values['passed']}/{values['total']}")
            print("Scripted checks only. See data/local/lab/intake-evaluation.json")
            return int(any(m["passed"] != m["total"] for m in report["metrics"].values()))
        if args.action == "draft":
            from .wording import choose

            selector = partial(choose, ROOT) if args.llm else None
            result = review_case(args.case, _retrieve, selector, urgent=args.urgent)
            print(json.dumps(result, indent=2))
            return 0

        from . import index

        if args.action == "setup":
            encoder = Encoder(ROOT, download=True)
            CrossEncoder(ROOT, download=True)
            with index.local_index(ROOT) as db:
                index.build(db, encoder)
            print(f"Ready. Indexed {len(index.CARDS)} synthetic passages in local Qdrant.")
            return 0

        with _experiment(rerank=args.action == "evaluate" or args.rerank) as experiment:
            if args.action == "evaluate":
                from .evaluate import evaluate

                report = evaluate(experiment, index.REVISION)
                write_atomic(ROOT / "evaluation.json", json_bytes(report))
                print("Group         Method        First   Top 5   Median ms")
                for group in ("development", "challenge"):
                    for method, values in report[group]["scorecard"]["All"].items():
                        size = values["count"]
                        print(
                            f"{group:13} {method:10} {values['top1']:3}/{size}  "
                            f"{values['top5']:3}/{size}   {values['median_ms']}"
                        )
                print(
                    f"Stops: {report['stops_passed']}/{report['stops_tested']}. "
                    "See data/local/lab/evaluation.json"
                )
                return int(report["stops_passed"] != report["stops_tested"])
            print(json.dumps(describe(experiment.compare(args.query, args.topic)), indent=2))
            return 0
    except ImportError as exc:
        raise ValueError(
            "Install the optional packages with python -m pip install -r requirements-lab.txt"
        ) from exc
    except HTTPException as exc:
        raise ValueError("Model transfer was interrupted. Retry the setup command.") from exc
    except RuntimeError as exc:
        raise ValueError(f"Local lab unavailable: {exc}") from exc
