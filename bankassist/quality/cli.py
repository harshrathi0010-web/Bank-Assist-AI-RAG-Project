"""Offline quality dashboard for fictional conversations only."""

import json
import sys
from pathlib import Path

from ..catalog import STORE
from ..collection import json_bytes, write_atomic
from .experiment import evaluate

DESTINATION = STORE / "quality"


def register(commands):
    parser = commands.add_parser("quality", help="Evaluate the Phase 6D customer conversations")
    parser.add_argument("--search", choices=["lite", "e5", "rerank"], default="lite")
    parser.add_argument("--split", choices=["development", "validation", "all"], default="all")
    parser.add_argument(
        "--qwen", action="store_true", help="Try one local Hinglish ATM wording call after scoring"
    )
    parser.add_argument("--strict", action="store_true", help="Exit 2 if a target is missed")


def render(data):
    # The renderer uses textContent for every case and never requests assets.
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    return template.replace("__REPORT__", raw)


def run(args):
    try:
        report = evaluate(args.search, args.split, qwen=args.qwen)
    except ImportError:
        print(
            "Install optional packages with python -m pip install -r requirements-lab.txt",
            file=sys.stderr,
        )
        return 1
    except (ValueError, RuntimeError, OSError) as exc:
        print("Quality run failed.", exc, file=sys.stderr)
        if args.search != "lite":
            print(
                "Stop any other process using the index. Check python -m bankassist lab setup.",
                file=sys.stderr,
            )
        return 1
    stem = f"{args.search}-{args.split}" + ("-qwen" if args.qwen else "")
    output = DESTINATION / stem
    html = render(report)
    write_atomic(output.with_suffix(".json"), json_bytes(report))
    write_atomic(output.with_suffix(".html"), html.encode("utf-8"))
    for name, slice_ in report["by_split"].items():
        overall = slice_["overall"]
        print(f"{name} · {overall['hits']}/{overall['total']} chat checks")
    for method, metrics in report["summary"]["rankings"].items():
        print(
            f"{method} · first {metrics['top1']['hits']} · top five {metrics['recall5']['hits']}/{metrics['recall5']['total']}"
        )
    if report["wording"]:
        print("Hinglish ATM wording:", report["wording"]["method"])
    print("Dashboard:", output.with_suffix(".html"))
    if report["warnings"]:
        print("Review:", ", ".join(report["warnings"]))
    return 2 if args.strict and report["warnings"] else 0
