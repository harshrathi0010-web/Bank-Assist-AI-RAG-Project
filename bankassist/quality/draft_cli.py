"""Local comparison of the two staff follow-ups. No live complaints or account access."""

import json
import sys
import webbrowser
from pathlib import Path

from ..catalog import STORE
from ..collection import json_bytes, write_atomic

DESTINATION = STORE / "quality" / "drafts"


def register(commands):
    parser = commands.add_parser("draft-quality", help="Evaluate 6E.3 staff drafts in isolation")
    parser.add_argument("--search", choices=["lite", "e5"], default="lite")
    parser.add_argument(
        "--pdf", action="store_true", help="Require the verified local S1 extraction"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--qwen",
        dest="model",
        action="store_const",
        const="sample",
        help="Try local Qwen once for Hinglish ATM",
    )
    modes.add_argument(
        "--qwen-all",
        dest="model",
        action="store_const",
        const="all",
        help="Try all nine local Qwen selections sequentially",
    )
    parser.set_defaults(model="off")
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Compare compact and full Qwen calls on Hinglish ATM or each --qwen-all case",
    )
    parser.add_argument(
        "--max-p95-ms", type=int, help="Optional Qwen selection latency target in ms"
    )
    parser.add_argument("--strict", action="store_true", help="Exit 2 if any target is missed")
    parser.add_argument("--open", action="store_true", help="Open the offline report in a browser")


def render(report):
    raw = json.dumps(report, allow_nan=False, ensure_ascii=False).replace("<", r"\u003c")
    template = Path(__file__).with_name("draft_review.html").read_text(encoding="utf-8")
    return template.replace("__REPORT__", raw)


def run(args):
    from .draft_benchmark import evaluate

    try:
        report = evaluate(
            args.search,
            pdf=args.pdf,
            model=args.model,
            compare=args.compare,
            limit_ms=args.max_p95_ms,
            progress=lambda text: print(text, flush=True),
        )
        stem = f"{args.search}-{report['source']}-{report['model']}" + (
            "-compare" if args.compare else ""
        )
        output = DESTINATION / stem
        page = render(report)
        write_atomic(output.with_suffix(".json"), json_bytes(report))
        write_atomic(output.with_suffix(".html"), page.encode("utf-8"))
    except ImportError:
        print("Install the optional packages from requirements-lab.txt.", file=sys.stderr)
        return 1
    except (ValueError, OSError, RuntimeError) as exc:
        print("Draft evaluation failed.", exc, file=sys.stderr)
        if args.search == "e5":
            print("Stop other index users and check bankassist lab setup.", file=sys.stderr)
        return 1
    summary = report["summary"]
    for label, metric in (
        ("Wording pairs", "pairs"),
        ("Withheld controls", "controls"),
        ("Qwen selections", "accepted"),
    ):
        count = summary[metric]
        if count["total"]:
            print(f"{label}: {count['hits']}/{count['total']}")
    if report["recheck_ms"] is not None:
        print(f"PDF scan {report['source_ms']} ms, recheck {report['recheck_ms']} ms")
    times = summary["qwen_ms"]
    if times["n"]:
        print(f"Qwen selection p50 {times['p50']} ms, p95 {times['p95']} ms (n={times['n']})")
    if summary["repeat_ms"]["n"]:
        print("Repeated selection p50", summary["repeat_ms"]["p50"], "ms")
    if summary["faster"]["total"]:
        print(
            "Matched calls · full p50",
            summary["full_ms"]["p50"],
            "ms · compact p50",
            summary["paired_compact_ms"]["p50"],
            "ms",
        )
    if summary["warnings"]:
        print("Review:", ", ".join(summary["warnings"]))
    print("Training comparison only. No customer release.")
    print("Dashboard:", output.with_suffix(".html"))
    if args.open:
        try:
            webbrowser.open(output.with_suffix(".html").resolve().as_uri())
        except (webbrowser.Error, OSError):
            print("Open the dashboard path above in your browser.")
    return 2 if args.strict and summary["warnings"] else 0
