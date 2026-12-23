"""Fictional PDF rows only. CI requires no external downloads or policy approval."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from bankassist import policy
from bankassist.__main__ import main
from bankassist.layouts import SectionText
from bankassist.passages import Passage
from bankassist.policy import evidence
from bankassist.policy.evaluate import METHODS, evaluate, summarize
from bankassist.policy.probes import CASES, LANGUAGES, STOPS
from bankassist.policy.report import render
from bankassist.policy.retrieval import Retriever, scope, screen


def passage(source, locator, topic, text="Demo only"):
    return Passage(
        id=f"{source}:fixture:{locator}",
        source_id=source,
        publisher="RBI",
        title="Example",
        edition="fictional",
        sha256="a" * 64,
        url="https://example.invalid/fictional.pdf",
        scope_note="Fixture",
        review_status="candidate",
        section=SectionText(locator, (topic,), (4,), "Example", text, "Shared demo", (3,)),
    )


@pytest.fixture
def sample(monkeypatch, tmp_path):
    corpus = SimpleNamespace(
        rejected={},
        passages=(
            passage("S1", "4(a)", "upi", "UPI transfer to beneficiary"),
            passage("S1", "4(b)", "upi", "UPI missing merchant confirmation"),
            passage("S1", "2(b)", "cards", "Card payment at physical terminal"),
            passage("S1", "2(c)", "cards", "Card payment merchant online"),
        ),
    )
    monkeypatch.setattr(policy, "STORE", tmp_path)
    monkeypatch.setattr(policy, "read_corpus", lambda *_: corpus)
    return corpus


@pytest.mark.parametrize(("reason", "query"), STOPS)
def test_stops_before_any_retrieval(reason, query, monkeypatch, capsys):
    monkeypatch.setattr(policy, "read_catalog", lambda: pytest.fail("catalog opened"))
    assert main(["policy", "search", query]) == 0
    raw = capsys.readouterr().out
    assert query not in raw
    data = json.loads(raw)
    assert data["hits"] == [] and data["status"] == reason
    if reason == "clarify_payment_type":
        assert set(data["question"]) == set(LANGUAGES)


def test_cli_protects_mixed_and_conflicting_examples(monkeypatch, capsys):
    monkeypatch.setattr(policy, "read_catalog", lambda: pytest.fail("catalog opened"))
    for text, channel in [
        ("card swipe at shop", "card-online"),
        ("UPI payment to a shop", "upi-person"),
        ("UPI to friend", "card-transfer"),
    ]:
        assert main(["policy", "search", text, "--channel", channel]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "conflicting_channel"
    assert screen("I did not make a UPI payment, my PIN is 0000") == "urgent_review"
    assert screen("UPI transfer to a friend or merchant") == "clarify_payment_type"
    assert screen("ATM ०० ००") == "sensitive_input"
    with pytest.raises(ValueError):
        screen(" " * 501 + "ATM")


def test_long_advisory_is_split_without_losing_the_second_half():
    p = passage("S3", "advisory", "fraud", "Intro Do’s Good Don’ts Bad")
    s = evidence.snapshot((p,))
    assert [part.parent for part in s.chunks] == [p.id, p.id]
    assert s.chunks[0].text.endswith("Intro")
    assert s.chunks[1].text.endswith("Do’s Good Don’ts Bad")
    with pytest.raises(ValueError, match="boundaries"):
        evidence.split(passage("S3", "advisory", "fraud"))
    with pytest.raises(ValueError, match="unique"):
        evidence.snapshot((p, p))


def test_review_is_local_and_bound_to_exact_content(sample, tmp_path, capsys):
    args = [
        "policy",
        "search",
        "UPI shop confirmation",
        "--method",
        "bm25",
        "--channel",
        "upi-merchant",
    ]

    def call(argv):
        assert main(argv) == 0
        return json.loads(capsys.readouterr().out)

    assert call(args + ["--checked-only"])["hits"] == []
    review = ["policy", "review", "S1", "4(b)"]
    view = call(review)
    assert view["shared_conditions"] == "Shared demo"
    assert view["citation"]["url"].endswith("#page=4")
    assert view["citation"]["context_urls"][0].endswith("#page=3")
    assert main(review + ["--record", "checked", "--fingerprint", "wrong"]) == 1
    assert "again" in capsys.readouterr().err
    updated = review + ["--fingerprint", view["fingerprint"], "--record"]
    call(updated + ["checked"])
    (hit,) = call(args + ["--checked-only"])["hits"]
    assert hit["extraction"] == "checked" and hit["review_status"] == "candidate"
    assert hit["locator"] == "4(b)" and hit["channel"] == "upi-merchant"
    original = sample.passages[1]
    changed = original.model_copy(update={"section": replace(original.section, context="New")})
    assert evidence.snapshot((original,)).revision != evidence.snapshot((changed,)).revision
    assert not evidence.eligible(
        (changed,), evidence.decisions(tmp_path / "policy"), checked_only=True
    )
    call(updated + ["withdrawn"])
    assert call(args)["hits"] == []
    assert call(args[:-2])["hits"] == []
    (tmp_path / "policy" / "reviews.json").write_text("{")
    assert main(args) == 1 and "Invalid extraction" in capsys.readouterr().err


def test_bad_snapshot_and_no_eligible_passage_stop_before_model(sample, capsys):
    assert main(["policy", "search", "ATM cash withdrawal", "--topic", "atm"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "insufficient_evidence"
    sample.rejected["S1"] = "tamper"
    assert main(["policy", "build"]) == 1
    assert "verification failed" in capsys.readouterr().err


def test_reports_count_misses_and_keep_translations_related(sample):
    calls = []
    parents = tuple(passage(source, loc, topic) for topic, source, loc, *_ in CASES)

    def dense(query, ids):
        calls.append(query)
        return [parents[0].id] if parents[0].id in ids else []

    engine = Retriever(parents, dense)
    report = evaluate(engine, "rev")
    assert len(set(calls)) == 3 * len(CASES)
    assert len(calls) == 2 * len(set(calls))
    assert report["filtered_search"]["count"] == 42
    assert len(report["results"]) == 42 and report["distinct_cases"] == 14
    assert report["stops_passed"] == len(STOPS)
    assert all(
        m["count"] == 14 for m in (group["vector"] for group in report["by_language"].values())
    )
    assert report["overall"]["vector"]["top1"] == 3
    assert report["overall"]["vector"]["mrr_at_5"] == round(1 / 14, 4)
    assert report["overall"]["vector"]["recall_at_5"] == round(1 / 14, 4)
    assert report["results"][0]["expected"] == parents[0].id
    assert not any(query in json.dumps(report, ensure_ascii=False) for query in calls)
    report["results"][0]["expected"] = "S1:test:<script>alert(1)</script>"
    html = render(report).decode()
    assert "<script>" not in html and "&lt;script&gt;" in html and html.count("<details>") == 42
    assert "Outside top 5" in html
    with pytest.raises(ValueError, match="Missing or withdrawn"):
        evaluate(Retriever(sample.passages, dense), "rev")
    with pytest.raises(ValueError, match="permitted"):
        Retriever(parents, lambda *_: ["bad"]).compare("UPI paid a merchant")


def test_metric_arithmetic():
    rows = [
        {"rank": dict.fromkeys(METHODS, rank), "ms": dict.fromkeys(METHODS, ms)}
        for rank, ms in [(1, 1), (2, 2), (5, 3), (None, 9)]
    ]
    assert summarize(rows)["hybrid"] == {
        "count": 4,
        "top1": 1,
        "top5": 3,
        "recall_at_5": 0.75,
        "mrr_at_5": 0.425,
        "timed": 4,
        "mean_ms": 3.75,
        "p95_ms": 9,
    }
    assert summarize([])["bm25"]["mrr_at_5"] is None


def test_filters_follow_query_words_and_explicit_fact():
    assert scope("ATM debit card") == {"topic": "atm", "channel": None}
    assert scope("KYC suspicious link", topic="fraud")["topic"] == "fraud"
    assert scope("UPI transfer to a friend")["channel"] == "upi-person"
    assert scope("दुकान पर यूपीआई भुगतान")["channel"] == "upi-merchant"
    assert scope("card swipe at a terminal")["channel"] == "card-pos"
    assert scope("online card payments")["channel"] == "card-online"
    assert scope("credit card payment", channel="card-transfer")["channel"] == "card-transfer"
    assert scope("ATM card withdrawal", topic="upi") is None
    assert screen("This is not my transaction on UPI") == "urgent_review"
    assert screen("I didn't make that card payment") == "urgent_review"


def test_cli_rechecks_withdrawals_during_ranking(sample, monkeypatch, tmp_path, capsys):
    compare = Retriever.compare
    item = sample.passages[1]

    def withdraw(self, query):
        evidence.record(tmp_path / "policy", item, evidence.fingerprint(item), "withdrawn")
        return compare(self, query)

    monkeypatch.setattr(Retriever, "compare", withdraw)
    assert main(["policy", "search", "UPI shop confirmation", "--method", "bm25"]) == 1
    captured = capsys.readouterr()
    assert "changed during search" in captured.err and not captured.out
