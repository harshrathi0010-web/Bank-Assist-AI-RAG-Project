"""CLI for offline preparation, passage search and local development measurements."""

import argparse
import json
from typing import get_args

from .catalog import STORE, Topic, read_catalog
from .collection import json_bytes, write_atomic
from .passages import load_passages, prepare
from .search import BM25, review_gate

COMMANDS = ("prepare", "search", "benchmark", "review")


def register(commands) -> None:
    commands.add_parser("prepare", help="Build research passages from supported local PDFs")
    commands.add_parser("review", help="Write a local S1 page and row comparison")
    search = commands.add_parser("search", help="Rank candidate passages for synthetic queries")
    search.add_argument("query", help="Synthetic query only. Avoid personal data in shell history.")
    search.add_argument("--topic", choices=get_args(Topic))
    search.add_argument("--limit", type=int, choices=range(1, 6), default=5)
    commands.add_parser("benchmark", help="Compare literal and BM25 matches on development probes")


def run(args: argparse.Namespace) -> int:
    if args.command == "search":
        # This branch must work even without a catalog, index or network.
        reason = review_gate(args.query)
        if reason:
            print(json.dumps({"status": reason, "hits": []}))
            return 0

    sources = read_catalog()
    if args.command == "prepare":
        corpus = prepare(sources, STORE)
        print(
            json.dumps(
                {
                    "status": "research_only",
                    "passages": len(corpus.passages),
                    "included": list(corpus.native_hashes),
                    "skipped": corpus.skipped,
                    "rejected": corpus.rejected,
                },
                indent=2,
            )
        )
        return 1 if corpus.rejected or not corpus.passages else 0

    passages = load_passages(sources, STORE)
    if args.command == "review":
        from .review import write_review

        write_review(passages, STORE)
        print("Open data/local/review.html to compare S1 page 4 with its passages.")
        return 0

    if args.command == "benchmark":
        from .benchmark import benchmark

        report = benchmark(passages)
        write_atomic(STORE / "benchmark.json", json_bytes(report))
        print(json.dumps({key: value for key, value in report.items() if key != "results"}))
        print("See data/local/benchmark.json for ranks, passage IDs and search time.")
        return 0

    hits = BM25(passages).search(args.query, topic=args.topic, limit=args.limit)
    # Show citations, never a generated reply or an isolated policy deadline.
    evidence = []
    for hit in hits:
        passage = hit.passage
        section = passage.section
        evidence.append(
            {
                "source": passage.source_id,
                "pages": section.pages,
                "locator": section.locator,
                "heading": section.heading,
                "context_pages": section.context_pages,
                "edition": passage.edition,
                "review_status": passage.review_status,
                "url": f"{passage.url}#page={section.pages[0]}",
                "id": passage.id,
                "score": round(hit.score, 5),
            }
        )
    print(
        json.dumps(
            {
                "status": "research_only" if hits else "insufficient_evidence",
                "hits": evidence,
            },
            indent=2,
        )
    )
    return 0
