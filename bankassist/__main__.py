"""Command-line entry point for a local BankAssist workspace."""

import argparse
import json
import sys

from . import lab, policy, research
from .catalog import read_catalog
from .quality import cli as quality
from .quality import draft_cli


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalog", help="Validate and list all candidate sources offline")
    ingest = commands.add_parser("collect", help="Check pinned PDFs and extract pages locally")
    mode = ingest.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Use only the local PDF cache")
    mode.add_argument("--refresh", action="store_true", help="Recheck issuer copies against hashes")
    ingest.add_argument(
        "--ocr", action="store_true", help="Use pdftoppm and tesseract on empty pages"
    )
    ingest.add_argument("--source", help="Process one registered source, e.g. S1")
    preview = commands.add_parser("find", help="Find a phrase in extracted research pages")
    preview.add_argument("phrase")
    preview.add_argument("--ocr", action="store_true", help="Read the separate OCR run")
    api = commands.add_parser("serve", help="Start a loopback-only catalog API")
    api.add_argument("--port", type=int, default=8000)
    desk = commands.add_parser("desk", help="Open the local synthetic review desk")
    desk.add_argument("--port", type=int, default=8010)
    desk.add_argument(
        "--open",
        dest="open_role",
        nargs="?",
        const="executive",
        choices=("executive", "reviewer"),
        help="Open a private role link in your default browser (default: executive)",
    )
    platform = commands.add_parser("platform", help="Run the local complaint platform")
    platform.add_argument("--port", type=int, default=8020)
    platform.add_argument(
        "--open",
        dest="open_role",
        nargs="?",
        const="customer",
        choices=("customer", "customer2", "executive", "executive2", "admin", "all"),
    )
    platform.add_argument(
        "--qwen", action="store_true", help="Enable optional executive wording via local Ollama"
    )
    accounts = commands.add_parser(
        "accounts", help="Run the local platform with registered accounts"
    )
    accounts.add_argument(
        "--chat-search",
        choices=("lite", "e5", "rerank"),
        default="lite",
        help="Select text search, local E5 hybrid or E5 plus cross-encoder",
    )
    accounts.add_argument("--port", type=int, default=8030)
    accounts.add_argument("--open", action="store_true", help="Open the account sign-in page")
    accounts.add_argument("--qwen", action="store_true", help="Enable local Ollama wording")
    accounts.add_argument(
        "--init-admin",
        metavar="USERNAME",
        help="Create the first admin interactively. Add --open to start the server.",
    )
    research.register(commands)
    lab.register(commands)
    quality.register(commands)
    draft_cli.register(commands)
    policy.register(commands)
    args = parser.parse_args(argv)

    if args.command == "draft-quality":
        return draft_cli.run(args)

    if args.command in (*research.COMMANDS, "lab", "policy", "quality"):
        try:
            if args.command == "quality":
                return quality.run(args)
            if args.command == "lab":
                return lab.run(args)
            if args.command == "policy":
                return policy.run(args)
            return research.run(args)
        except (OSError, ValueError) as exc:
            print(f"{args.command} failed: {exc}", file=sys.stderr)
            return 1

    if args.command in ("serve", "desk", "platform", "accounts") and not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")

    if args.command == "accounts":
        from .platform import cli

        return cli.run(args)

    if args.command == "platform":
        from . import platform as portal

        portal.serve(args.port, args.open_role, qwen=args.qwen)
        return 0

    if args.command == "desk":
        from .desk import serve

        serve(args.port, open_role=args.open_role)
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "bankassist.api:create_app",
            factory=True,
            host="127.0.0.1",
            port=args.port,
            access_log=False,
        )
        return 0

    sources = read_catalog()
    if args.command == "catalog":
        for source in sources:
            state = "pinned" if source.sha256 else "reference only"
            print(f"{source.id:4} {source.publisher:5} {state:15} {source.title}")
        return 0

    if args.command == "find":
        from .preview import page_matches

        if not args.phrase.strip():
            parser.error("Provide a non-empty phrase")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        print("Unreviewed local excerpts only. This is not customer advice.")
        hits = 0
        for hit in page_matches(sources, args.phrase, ocr=args.ocr):
            print(f"{hit['id']} p.{hit['page']} [{hit['method']}] {hit['excerpt']}")
            hits += 1
        if not hits:
            print("No matching local pages. Check the collection report or run collect first.")
        return 0

    from .collection import collect

    if args.source:
        sources = tuple(s for s in sources if s.id == args.source)
        if not sources:
            parser.error("Unknown source ID. Run 'python -m bankassist catalog'.")
    result = collect(sources, offline=args.offline, refresh=args.refresh, ocr=args.ocr)
    for row in result["sources"]:
        print(row["id"], row["status"], row.get("error", ""))
        for flag in ("needs_ocr", "ocr_unreviewed"):
            if row.get(flag):
                print(f"    {flag} on pages {row[flag]}")
    print(json.dumps({k: result[k] for k in ("verified", "references", "failed", "pages")}))
    print("Research only. See data/local/last-run.json for this run.")
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
