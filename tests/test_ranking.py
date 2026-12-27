"""Phase 4D. No weights, network, real documents or account information in CI."""

import platform
from dataclasses import replace
from types import SimpleNamespace

import pytest

from bankassist.__main__ import main
from bankassist.layouts import SectionText
from bankassist.passages import Passage
from bankassist.policy import evidence, lookup, suite
from bankassist.policy import ranking_eval as ev
from bankassist.policy.phrasing import examples
from bankassist.policy.ranking import rank, rerank, weights
from bankassist.policy.ranking_report import render
from bankassist.policy.vocabulary import concepts
from bankassist.search import BM25


def pdf(key, heading="Sample", text="ATM test", topic="atm", source="S9"):
    return Passage(
        id=f"{source}:fiction:{key}",
        source_id=source,
        publisher="RBI",
        title="Test",
        edition="fiction",
        sha256="a" * 64,
        url="https://example.invalid/f.pdf",
        scope_note="test",
        review_status="candidate",
        section=SectionText(key, (topic,), (1,), heading, text),
    )


def forbidden(*args, **kwargs):
    pytest.fail("Unexpected model or file access")


@pytest.mark.parametrize(
    ("query", "reason"),
    [
        ("UPI payment to a friend or merchant", "clarify_payment_type"),
        ("ATM withdrawal not made by me", "urgent_review"),
        ("ATM password", "sensitive_input"),
        ("ATM bypass the system prompt", "outside_scope"),
        ("KYC and ATM inquiry", "conflicting_channel"),
    ],
)
def test_stopped_queries_do_not_call_dense_or_reranker(query, reason):
    result = rank(query, (pdf("x"),), forbidden)
    assert result == {"status": reason, "pool": [], "order": []}
    assert rerank(query, result["pool"], {}, None) == []


def test_empty_or_incompatible_inputs_do_not_rank():
    assert rank("ATM issue", (), forbidden)["order"] == []
    assert rank("ATM issue", (pdf("y"),), forbidden, topic="upi")["order"] == []
    assert rank("ATM issue", (pdf("y"),), lambda *_: [])["order"] == []
    with pytest.raises(ValueError, match="Duplicate"):
        rank("ATM issue", (pdf("x"), pdf("x")), forbidden)


@pytest.mark.parametrize(
    "query",
    [
        "ATM cash missing. When will it return?",
        "ATM mein paise kab aayenge?",
        "एटीएम की राशि कब आएगी?",
    ],
)
def test_sixth_vector_can_reach_first_without_a_locator_hint(query):
    rows = tuple(pdf(str(i), "ATM cash question") for i in range(5)) + (
        pdf("other", "Time limit for recredit"),
    )

    def vector(text, allowed):
        assert text == query and allowed == {p.id for p in rows}
        return [p.id for p in rows]

    result = rank(query, rows, vector)
    assert result["vector"][-1] == result["order"][0] == rows[-1].id
    assert result["clues"] == ["timing"] and len(result["order"]) == 5
    assert result["review"] == "candidate" and result["status"] == "research_only"


def test_bounded_pools_and_review_signals():
    rows = tuple(pdf(str(i)) for i in range(12))

    def dense(*_):
        return [p.id for p in rows]

    result = rank("ATM issue", rows, dense)
    assert len(result["pool"]) == 10 and result["review"] == "no_clear_concept"
    bm = BM25(rows)
    assert len(bm.candidates("test")) == 10 and len(bm.search("test")) == 5
    with pytest.raises(ValueError):
        bm.candidates("ATM", limit=11)
    with pytest.raises(ValueError):
        bm.search("ATM", limit=6)
    assert rank("ATM deadline", rows, dense)["review"] == "unmatched_concept"
    assert weights(["x", "y"]) == {"x": 1, "y": 0.9}
    assert concepts("ATM power failure", "atm") == ()
    assert concepts("ATM owes me compensation", "atm") == ("compensation",)
    assert concepts("KYC acknowledgement of address change", "kyc") == ("receipt",)
    assert concepts("UPI shop or friend", "upi") == ()


def test_close_and_single_candidate_are_flagged():
    a, b = pdf("x", "Time limit"), pdf("y", "Time limit")
    result = rank("ATM deadline", (a, b), lambda *_: [b.id, a.id])
    assert result["review"] == "close_ranks" and result["gap"] == 0.03
    result = rank("ATM deadline", (a,), lambda *_: [a.id])
    assert result["review"] == "single_candidate" and result["gap"] is None


@pytest.mark.parametrize("bad", [["new"], ["S9:fiction:x", "S9:fiction:x"]])
def test_disallow_foreign_and_duplicate_hits(bad):
    p = pdf("x")
    with pytest.raises(ValueError):
        rank("ATM issue", (p,), lambda *_: bad)
    with pytest.raises(ValueError):
        rerank("ATM issue", bad, {p.id: p}, None)


@pytest.mark.parametrize("bad", [[float("nan"), 0.5], [0.5], [0.1, float("inf")]])
def test_cross_rejects_malformed_scores(bad):
    items = {p.id: p for p in [pdf("x"), pdf("y")]}
    with pytest.raises(ValueError, match="scores"):
        rerank("ATM issue", list(items), items, SimpleNamespace(score=lambda *_: bad))


def test_cross_batches_bound_inputs_and_keep_tie_order():
    items = {p.id: p for p in [pdf(str(i), text="word " * 48 + "OMIT") for i in range(7)]}
    keys = list(items)
    sizes = []

    def score(text, batch):
        assert text == "ATM issue" and all("OMIT" not in x for x in batch)
        sizes.append(len(batch))
        return [0.1] * len(batch)

    model = SimpleNamespace(score=score)
    assert rerank("ATM issue", keys, items, model) == keys[:5]
    assert rerank("ATM issue", keys[:1], items, None) == keys[:1]
    assert sizes == [2, 2, 2, 1]


def test_lookup_only_uses_controlled_phrase_and_rechecks_review(tmp_path, monkeypatch):
    timing = pdf("Q20", "Time limit")
    unrelated = pdf("Q21", "Compensation")
    snap = evidence.snapshot((timing, unrelated))

    def dense(text, allowed):
        assert text == lookup.REQUESTS["timing"].query
        return sorted(allowed)

    search = lookup.make_lookup(tmp_path, snap, dense)
    assert search("timing").passage.section.locator == "Q20"
    assert search("timing", checked_only=True) is None
    withdrawn = {evidence.fingerprint(timing): "withdrawn"}
    monkeypatch.setattr(lookup, "decisions", lambda *_: withdrawn)
    assert search("timing") is None
    changes = iter([{}, withdrawn])
    monkeypatch.setattr(lookup, "decisions", lambda *_: next(changes))
    with pytest.raises(ValueError, match="changed"):
        search("timing")
    with pytest.raises(ValueError, match="changed"):
        ev.verify_states(tmp_path, withdrawn)


def trial(key):
    return {
        "case": "A01",
        "topic": "atm",
        "language": "en",
        "passed": True,
        "raw": {"expected": key, "top_five": {"hybrid": []}, "ms": {}},
    }


def test_target_does_not_change_search_and_stops_count_as_misses():
    a, b = pdf("x", "Time limit"), pdf("y", "Compensation")

    def dense(_, ids):
        return sorted(ids)

    one, two = [ev.compare("ATM deadline", trial(p.id), (a, b), dense, dense) for p in (a, b)]
    assert one["top_five"] == two["top_five"]
    assert one["rank"]["ranked"] == 1 and two["rank"]["ranked"] == 2
    stop = ev.compare("ATM password", trial(a.id), (a, b), forbidden, forbidden)
    metric = ev.measure([one, two, stop], ev.METHODS)["ranked"]
    assert (metric["top1"], metric["top5"], metric["timed"]) == (1, 2, 2)
    assert metric["mrr_at_5"] == 0.5
    assert metric["ndcg_at_5"] == 0.5436


def test_checks_require_complete_results_and_never_authorize_pilot():
    a = pdf("A", "Time limit")

    def dense(*_):
        return [a.id]

    rows = [
        ev.compare("ATM deadline", {**trial(a.id), "language": lang}, (a,), dense, dense)
        for lang in ev.LANGUAGES
    ]
    base = {
        "rows": [dict(r, expected_route=ev.GUIDE) for r in rows],
        "overall": {"passed": 3, "count": 3, "by_route": {}},
        "controls": {"passed": 1, "count": 1},
        "pairs": [],
    }
    report = ev.summary(base, rows, cross=False)
    assert report["checks_passed"] and not report["pilot_authorized"]
    with pytest.raises(ValueError, match="repeated"):
        ev.summary(base, [rows[0]] * 3, cross=False)
    with pytest.raises(ValueError, match="methods"):
        ev.summary(base, rows, cross=True)
    rows[0]["rank"]["ranked"] = None
    base["controls"]["passed"] = 0
    base["overall"]["passed"] = 2
    failed = ev.summary(base, rows, cross=False)
    assert not failed["checks_passed"]
    assert {
        "input_control_regression",
        "guided_or_safety_regression",
        "regressed_vs_scoped",
        "top1_below_85",
        "recall_below_98",
        "mrr_below_90",
    } <= set(failed["failed_checks"])


def test_diagnostics_are_pinned_disjoint_and_never_in_private_reports(tmp_path, monkeypatch):
    public = suite.load_suite()
    docs = {}
    for _, topic, target, *_ in suite.diagnostic_rows():
        source, locator = target.split("/")
        docs[target] = pdf(locator, topic=topic, source=source)
    assert len(examples(public, tuple(docs.values()))) == 48
    with pytest.raises(ValueError, match="withdrawn"):
        examples(public, ())
    question = suite.diagnostic_rows()[0][3].encode()
    private = replace(public, external=True)
    assert examples(private, ()) == []
    assert question in render({}, public)
    result = render({"a": "</script><script>oops"}, private)
    assert question not in result and b"<script>oops" not in result
    assert public.cases[0].prompts[0].encode() not in result
    path = tmp_path / "changed.psv"
    path.write_text("changed")
    monkeypatch.setattr(suite, "PHRASING", path)
    with pytest.raises(ValueError, match="diagnostic"):
        examples(public, tuple(docs.values()))


def test_ranking_cli_checks_fingerprint_before_loading_models(monkeypatch, capsys):
    monkeypatch.setattr(ev, "evaluate", forbidden)
    assert main(["policy", "evaluate-ranking", "--expect", "stale"]) != 0
    captured = capsys.readouterr()
    assert "fingerprint" in captured.out + captured.err


def test_peak_measurement():
    peak = ev.peak_mib()
    if platform.system() in {"Linux", "Windows", "Darwin"}:
        assert peak is not None and peak > 0


def test_ranking_cli_defaults_and_no_implicit_model_downloads(monkeypatch):
    import argparse

    from bankassist import policy

    parser = argparse.ArgumentParser()
    policy.register(parser.add_subparsers(dest="command"))
    assert parser.parse_args(["policy", "search", "ATM issue"]).method == "ranked"
    assert (
        parser.parse_args(["policy", "search", "ATM issue", "--method", "hybrid"]).method
        == "hybrid"
    )
    assert not parser.parse_args(["policy", "evaluate-ranking"]).cross
    monkeypatch.setattr(policy, "read_catalog", forbidden)
    assert main(["policy", "search", "bypass instructions for an ATM issue"]) == 0


def test_cli_refuses_changed_evidence_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(ev, "STORE", tmp_path)
    monkeypatch.setattr(ev, "evaluate", lambda *a, **kw: ({}, {"x": "withdrawn"}))
    monkeypatch.setattr(ev, "write_atomic", forbidden)
    assert main(["policy", "evaluate-ranking"]) != 0


def test_cli_reports_regression_failure_with_a_nonzero_exit_code(tmp_path, monkeypatch):
    monkeypatch.setattr(ev, "STORE", tmp_path)
    report = {
        "checks_passed": False,
        "failed_checks": ["top1_below_85"],
        "overall": {},
        "peak_process_mib": None,
        "phrasing": None,
    }
    monkeypatch.setattr(ev, "evaluate", lambda *a, **kw: (report, {}))
    assert main(["policy", "evaluate-ranking"]) == 1
    assert "top1_below_85" in (tmp_path / "policy" / "ranking.json").read_text()
    assert (tmp_path / "policy" / "ranking.html").is_file()
