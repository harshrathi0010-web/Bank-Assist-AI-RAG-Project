"""Optional local hybrid search. No catalog or banking files are read by this command."""

import argparse
import json
from http.client import HTTPException
from typing import get_args

from ..catalog import STORE, Topic
from ..collection import json_bytes, write_atomic
from .ranking import Experiment, describe, stop_reason

ROOT = STORE / "lab"


def register(commands) -> None:
    parser = commands.add_parser("lab", help="Run the optional synthetic multilingual experiment")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("setup", help="Fetch about 271 MB of model assets and index the fixtures")
    search = actions.add_parser("search", help="Compare synthetic passage rankings locally")
    search.add_argument("query", help="Fictional example only. The terminal may save commands.")
    search.add_argument("--topic", choices=get_args(Topic))
    search.add_argument(
        "--rerank", action="store_true", help="Also run the comparison cross-encoder"
    )
    actions.add_parser("evaluate", help="Run multilingual development queries and stop checks")


def run(args: argparse.Namespace) -> int:
    if args.action == "search":
        reason = stop_reason(args.query)
        if reason:
            print(json.dumps({"status": reason, "rankings": {}, "candidates": []}))
            return 0
    try:
        from . import index
        from .models import CrossEncoder, Encoder

        setup = args.action == "setup"
        encoder = Encoder(ROOT, download=setup)
        reranker = None
        if args.action != "search" or args.rerank:
            reranker = CrossEncoder(ROOT, download=setup)

        with index.local_index(ROOT) as db:
            if setup:
                index.build(db, encoder)
                print(f"Ready. Indexed {len(index.CARDS)} synthetic passages in local Qdrant.")
                return 0
            index.verify_index(db)

            def dense(query, topic):
                vector = encoder.embed([query], query=True)[0]
                return index.nearest(db, vector, topic)

            experiment = Experiment(dense, reranker)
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
        raise ValueError("Model transfer was interrupted. Run 'lab setup' again.") from exc
    except RuntimeError as exc:
        raise ValueError(f"Local lab unavailable: {exc}") from exc
