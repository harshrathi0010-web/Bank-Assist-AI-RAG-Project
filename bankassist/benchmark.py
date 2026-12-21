"""Small development probes, kept outside the corpus and separate from acceptance cases."""

from time import perf_counter_ns

from .passages import Passage
from .search import BM25

# Each synthetic query has one intended location. These are development examples,
# never independent validation, and should not be used to set release thresholds.
PROBES = (
    ("upi", "UPI transfer beneficiary not credited", "S1", "4(a)"),
    ("upi", "UPI merchant confirmation missing", "S1", "4(b)"),
    ("atm", "cash not dispensed", "S1", "1(a)"),
    ("atm", "ATM contact numbers complaint", "S9", "Q19"),
    ("cards", "card to card transfer", "S1", "2(a)"),
    ("cards", "online e-commerce merchant confirmation", "S1", "2(c)"),
    ("fraud", "KYC suspicious links", "S3", "advisory"),
    ("kyc", "periodic KYC address declaration", "S8", "Q24"),
    ("kyc", "KYC acknowledgment", "S8", "Q26"),
    ("atm", "ATM se paise nahi nikle", "S1", "1(a)"),
)


def benchmark(passages: tuple[Passage, ...]) -> dict:
    index = BM25(passages)
    ids = {(p.source_id, p.section.locator): p.id for p in passages}
    rows = []
    for topic, query, source_id, locator in PROBES:
        target = ids.get((source_id, locator))
        if target is None:
            raise ValueError(f"Benchmark needs {source_id} {locator}. Collect S1, S3, S8 and S9.")
        # Use the same passages for both methods. The original 'find' remains page-based.
        literal = [
            p.id
            for p in passages
            if query.casefold() in f"{p.section.heading} {p.section.text}".casefold()
        ]
        start = perf_counter_ns()
        ranked = [h.passage.id for h in index.search(query)]
        elapsed = perf_counter_ns() - start
        rows.append(
            {
                "topic": topic,
                "query": query,
                "expected": target,
                "literal_match": target in literal,
                "top_five": ranked,
                "rank": ranked.index(target) + 1 if target in ranked else None,
                "search_us": round(elapsed / 1000, 1),
            }
        )
    return {
        "purpose": "development only",
        "method": "BM25 with lexical expansion",
        "cases": len(rows),
        "literal_hits": sum(r["literal_match"] for r in rows),
        "top_one": sum(r["rank"] == 1 for r in rows),
        "top_five": sum(r["rank"] is not None for r in rows),
        "results": rows,
    }
