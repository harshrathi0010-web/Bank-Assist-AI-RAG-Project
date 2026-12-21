"""Test scoring and conservative CLI behaviour on synthetic text only."""

import json
import math

import pytest

from bankassist import research
from bankassist.__main__ import main
from bankassist.benchmark import PROBES, benchmark
from bankassist.layouts import SectionText
from bankassist.passages import Passage
from bankassist.search import BM25


def example(key, text, topic="upi", source="S1"):
    return Passage(
        id=f"{source}:demo:{key}",
        source_id=source,
        sha256="e" * 64,
        publisher="RBI",
        title="Demo",
        edition="Synthetic",
        url="https://example.invalid",
        scope_note="Test only",
        review_status="candidate",
        section=SectionText(key, (topic,), (4,), "Demo", text),
    )


def test_bm25_weights_and_ties():
    a = example("a", "alpha alpha")
    b = example("b", "beta beta")
    index = BM25((a, b))
    (row,) = index.search("ALPHA")
    # Equal lengths, two documents, one document with the term, two occurrences.
    assert row.score == pytest.approx(math.log(2) * 2 * 2.5 / (2 + 1.5))
    assert row == index.search("alpha alpha")[0]
    assert [h.passage.id for h in BM25((b, a)).search("demo")] == [a.id, b.id]
    assert not BM25(()).search("demo")
    assert not index.search("UPI se paise kat gaye")
    with pytest.raises(ValueError):
        index.search(" ")
    with pytest.raises(ValueError):
        index.search("demo", limit=6)


def test_keyword_queries_and_topic_filter():
    documents = (
        example("4(a)", "transfer beneficiary not credited"),
        example("4(b)", "merchant confirmation missing"),
        example("2(c)", "card merchant confirmation missing", "cards"),
    )
    index = BM25(documents)
    assert index.search("I sent money by UPI")[0].passage == documents[0]
    assert index.search("UPI shop confirmation")[0].passage == documents[1]
    assert [h.passage for h in index.search("merchant", topic="cards")] == [documents[2]]
    assert not index.search("merchant", topic="atm")
    assert not index.search("UPI failed payment")
    assert not index.search("UPI online checkout")
    assert all("upi" in hit.passage.section.topics for hit in index.search("UPI confirmation"))


@pytest.mark.parametrize(
    ("query", "status"),
    [
        ("I didn't authorize the payment", "urgent_review"),
        ("Unrecognised debit after a KYC call", "urgent_review"),
        ("Partial cash and a stolen card", "urgent_review"),
        ("ATM paid only some cash", "outside_scope"),
        ("Duplicate card payment", "outside_scope"),
    ],
)
def test_stops_before_io(monkeypatch, capsys, query, status):
    monkeypatch.setattr(research, "read_catalog", lambda: pytest.fail("Unexpected catalog access"))
    assert main(["search", query]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": status, "hits": []}


def test_benchmark_records_misses_and_citations():
    documents = {(s, k): example(k, "sample words", topic, s) for topic, _, s, k in PROBES}
    report = benchmark(tuple(documents.values()))
    assert report["cases"] == len(PROBES)
    assert report["top_one"] == report["top_five"] == 0
    for r in report["results"]:
        assert r["expected"] and r["rank"] is None and not r["top_five"]
        assert r["search_us"] >= 0
