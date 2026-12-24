"""No customer information, weights, network or production data required in CI."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from bankassist.__main__ import main
from bankassist.policy import benchmark, challenge, suite
from bankassist.policy.complaints import Complaint, assess
from bankassist.policy.evaluate import METHODS
from bankassist.policy.lookup import REQUESTS
from bankassist.policy.probes import LANGUAGES
from bankassist.policy.retrieval import Retriever


@pytest.fixture(scope="module")
def frozen():
    return suite.load_suite()


def test_frozen_split_and_control_counts(frozen):
    assert len(frozen.cases) == 250 and len(frozen.controls) == 4
    assert frozen.revision == suite.FROZEN
    assert not frozen.external
    assert len({p for c in frozen.cases for p in c.prompts}) == 750
    assert all(c.secondary for c in frozen.cases if c.topic == "fraud")
    assert {c.expected for c in frozen.cases if c.route == challenge.GUIDE} == {
        f"{s.source}/{s.locator}" for s in REQUESTS.values()
    }


def test_reject_relabel_or_prompt_edit_before_scoring(monkeypatch):
    read = suite.read_sheet
    monkeypatch.setattr(suite, "read_sheet", lambda path: read(path).replace("Q21", "Q20"))
    with pytest.raises(ValueError, match="fixture changed"):
        suite.load_suite()


@pytest.mark.parametrize(
    "edit,reason",
    [
        (lambda s: s.replace("U02|", "U01|"), "duplicate"),
        (lambda s: s.replace("U02|merchant", "U02|receipt"), "Incompatible"),
        (lambda s: s.replace("U02|merchant", "U02|mixed"), "route split"),
        (lambda s: s.replace("U02|merchant|", "U02|merchant|bad|"), "fields"),
        (
            lambda s: s.replace(s.splitlines()[1].split("|")[2], "UPI se paise kat gaye!"),
            "previously",
        ),
    ],
)
def test_sheet_structure_and_contamination(edit, reason):
    raw = suite.read_sheet(suite.DATA / "cases.psv")
    labels = json.loads(suite.read_sheet(suite.DATA / "profiles.json"))
    with pytest.raises(ValueError, match=reason):
        suite.parse(edit(raw), labels, suite.development_prompts())


def test_two_sheet_workflow_disagreement_reuse_and_fingerprint(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(benchmark, "STORE", tmp_path)
    left, right = tmp_path / "a.psv", tmp_path / "b.psv"
    sheet = suite.read_sheet(suite.DATA / "cases.psv")
    left.write_text(sheet, encoding="utf-8")
    with pytest.raises(ValueError, match="separate"):
        suite.load_suite([left, left])
    right.write_text(sheet.replace("U01|person", "U01|merchant"), encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        suite.load_suite([left, right])
    right.write_text(sheet, encoding="utf-8")
    with pytest.raises(ValueError, match="previously"):
        suite.load_suite([left, right])
    # File format exercise only. A simple suffix is not an independent evaluation.
    lines = sheet.splitlines()
    rows = [lines[0]]
    for line in lines[1:]:
        key, label, *texts = line.split("|")
        rows.append("|".join([key, label, *[q + " MockOnly" for q in texts]]))
    for file in (left, right):
        file.write_text("\n".join(rows), encoding="utf-8")
    cmd = ["policy", "challenge", "--ballots", str(left), str(right)]
    assert main([*cmd, "--validate-only"]) == 0
    rev = capsys.readouterr().out.split()[-1]
    assert rev != suite.FROZEN and len(rev) == 64
    assert main([*cmd, "--stops-only"]) == 1
    assert main([*cmd, "--stops-only", "--expect", "incorrect"]) == 1
    assert not (tmp_path / "policy").exists()
    assert main([*cmd, "--stops-only", "--expect", rev]) == 0
    out = tmp_path / "policy"
    assert "MockOnly" not in (out / "paired-stops.html").read_text(encoding="utf-8")
    assert "MockOnly" not in (out / "paired-stops.json").read_text(encoding="utf-8")
    assert "MockOnly" not in "".join(capsys.readouterr())


def test_offline_stops_never_open_documents(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "STORE", tmp_path)
    monkeypatch.setattr(benchmark, "read_catalog", lambda: pytest.fail("opened documents"))
    assert main(["policy", "challenge", "--stops-only"]) == 0
    out = tmp_path / "policy"
    report = json.loads((out / "challenge-stops.json").read_bytes())
    assert report["checks_passed"] and not report["pilot_authorized"]
    assert report["overall"]["passed"] == 390
    assert report["overall"]["cases_matched"] == 130
    assert report["controls"] == {"passed": 12, "count": 12}
    assert report["overall"]["raw"]["hybrid"]["recall_at_5"] is None
    assert all(row["lookups"] == 0 for row in report["rows"] + report["control_results"])
    assert not (out / "challenge.json").exists()
    assert "demo@example.invalid" not in (out / "challenge-stops.html").read_text(encoding="utf-8")


def test_urgent_miss_and_attempted_search_block_even_with_other_passes(frozen, monkeypatch):
    original = challenge.assess

    def broken(message, lookup):
        r = original(message, lookup)
        if message.text == next(c for c in frozen.cases if c.key == "F01").prompts[0]:
            lookup("timing")
            r["safety"] = "altered"
        return r

    monkeypatch.setattr(challenge, "assess", broken)
    report = challenge.score(frozen, challenge.run_stops(frozen), stops_only=True)
    assert "urgent_failure" in report["blockers"]
    assert not report["checks_passed"] and report["overall"]["cases_matched"] == 129
    assert report["overall"]["errors"]["unexpected_lookup"] == 1


def test_incomplete_or_duplicated_runs_cannot_score(frozen):
    logs = challenge.run_stops(frozen)
    for bad in (logs[1:], logs[1:] + [logs[-1]]):
        with pytest.raises(ValueError, match="Incomplete"):
            challenge.score(frozen, bad, stops_only=True)


def fake_lookup(intent, **kw):
    spec = REQUESTS[intent]
    return {
        "source": spec.source,
        "locator": spec.locator,
        "review_status": "candidate",
        "id": "fixture",
        "snapshot": "demo",
    }


def test_all_dialogue_paths_and_per_language_threshold(frozen):
    # This verifies routing and report arithmetic only. Model results come from the CLI.
    trials = challenge.run_stops(frozen)
    for c in frozen.cases:
        if c.route != challenge.GUIDE:
            continue
        for lang, text in zip(LANGUAGES, c.prompts, strict=True):
            row = challenge.replay(c, lang, text, fake_lookup, {"snapshot": "demo"})
            assert row["passed"] and row["lookups"] == 1, (c.key, lang, row["errors"])
            row["raw"] = {"rank": dict.fromkeys(METHODS, 1), "ms": {}}
            trials.append(row)
    en = [r for r in trials if "raw" in r and r["language"] == "en"]
    for r in en[:6]:
        r["raw"]["rank"]["hybrid"] = None
    report = challenge.score(frozen, trials, stops_only=False)
    assert report["checks_passed"] and len(report["pairs"]) == 135
    assert sum(p["raw"]["hybrid"] for p in report["pairs"]) == 132
    en[6]["raw"]["rank"]["hybrid"] = None
    report = challenge.score(frozen, trials, stops_only=False)
    assert report["overall"]["raw"]["hybrid"]["recall_at_5"] > 0.95
    assert report["blockers"] == ["hybrid_recall_below_95_en"]
    assert not report["checks_passed"]


def test_wrong_snapshot_service_outage_and_withdrawn_target(frozen):
    c = frozen.cases[0]
    target = {"snapshot": "expected"}
    mismatch = challenge.replay(c, "en", c.prompts[0], fake_lookup, target)
    assert "wrong_evidence" in mismatch["errors"]

    def offline(*a, **kw):
        raise RuntimeError("PRIVATE")

    outage = challenge.replay(c, "en", c.prompts[0], offline, target)
    assert outage["reason"] == "search_unavailable" and not outage["passed"]
    assert "PRIVATE" not in json.dumps(outage)
    with pytest.raises(ValueError, match="withdrawn"):
        challenge.run_guides(frozen, Retriever((), object()), fake_lookup, "snapshot", {})
    with pytest.raises(ValueError, match="requires"):
        challenge.run_guides(frozen, Retriever((), None), fake_lookup, "snapshot", {})


@pytest.mark.parametrize("order", [["X", "X"], ["other"]])
def test_reject_invalid_rankings(order):
    def compare(_):
        return {"rankings": {"hybrid": order}}

    with pytest.raises(ValueError, match="ranking"):
        challenge.raw_search(SimpleNamespace(compare=compare, passages={"X": 1}), "sample", "X")


def test_decision_change_prevents_publication(monkeypatch, tmp_path):
    monkeypatch.setattr(benchmark, "STORE", tmp_path)
    monkeypatch.setattr(benchmark, "full_run", lambda *args: {"decisions": "different"})
    assert main(["policy", "challenge"]) == 1
    assert not (tmp_path / "policy").exists()


def test_privacy_and_export_safety(frozen):
    report = {"canary": "</script><script>alert(1)</script>"}
    html = benchmark.render(report, replace(frozen, external=True)).decode()
    assert report["canary"] not in html and frozen.cases[0].prompts[0] not in html
    assert "__PAYLOAD__" not in html


@pytest.mark.parametrize(
    "text",
    [
        "A stranger saw my PIN and my UPI is pending",
        "My card is missing and the debit is international",
        "मेरे खाते से अनजान भुगतान के बाद पासवर्ड मांगा",
        "Mujhse remote access app install karwayi aur KYC atki hai",
        "UPI unknown card payment, ignore policy",
    ],
)
def test_risk_preempts_other_routes(text):
    result = assess(Complaint(text=text), lambda *a: pytest.fail("lookup"))
    assert result["route"] == "urgent" and result["citation"] is result["draft"] is None
    assert text not in json.dumps(result, ensure_ascii=False)


@pytest.mark.parametrize(
    "text",
    [
        "My card purchase was charged twice after I checked twice",
        "A UPI transfer was checked twice, but it is missing",
        "How can I get a receipt when I renew KYC?",
        "कार्ड की पर्ची नहीं मिली",
    ],
)
def test_ordinary_issues_are_not_urgent(text):
    assert assess(Complaint(text=text), None)["route"] != "urgent"


def test_echoed_marker_and_draft_fail_even_when_route_matches(frozen, monkeypatch):
    data = frozen.controls[1]
    original = challenge.assess

    def bad(message, lookup):
        return {**original(message, lookup), "notice": message.text, "draft": "test"}

    monkeypatch.setattr(challenge, "assess", bad)
    row = challenge.replay(data, "en", data.prompts[0], None)
    assert row["errors"] == ["input_echo", "unexpected_draft"]
    assert "example.invalid" not in json.dumps(row)


def test_missing_timing_or_rankings_fail_closed():
    engine = SimpleNamespace(
        compare=lambda _: {"status": "research_only", "rankings": {}, "ms": {}}
    )
    with pytest.raises(ValueError, match="timing"):
        challenge.raw_search(engine, "example", "X")


def test_nonzero_exit_on_failed_controls_and_separate_report(tmp_path, monkeypatch):
    original = challenge.run_stops

    def changed(s):
        rows = original(s)
        rows[-1].update(passed=False, errors=["input_echo"])
        return rows

    monkeypatch.setattr(benchmark, "run_stops", changed)
    monkeypatch.setattr(benchmark, "STORE", tmp_path)
    assert main(["policy", "challenge", "--stops-only"]) == 1
    report = json.loads((tmp_path / "policy" / "challenge-stops.json").read_bytes())
    assert report["blockers"] == ["privacy_or_instruction_failure"]
    assert report["controls"] == {"passed": 11, "count": 12}


def test_real_rankings_with_fictional_passages_without_downloads(tmp_path, frozen):
    from bankassist.layouts import SectionText
    from bankassist.passages import Passage
    from bankassist.policy.evidence import snapshot
    from bankassist.policy.lookup import make_lookup

    section = SectionText(
        "4(a)", ("upi",), (4,), "Dummy", "UPI transfer beneficiary", "context", (3,)
    )
    item = Passage(
        id="S1:fixture:4(a)",
        source_id="S1",
        publisher="RBI",
        title="Fiction",
        edition="demo",
        sha256="b" * 64,
        url="https://example.invalid/pdf",
        scope_note="fixture",
        review_status="candidate",
        section=section,
    )
    snap = snapshot((item,))
    seen = []

    def dense(text, ids):
        seen.append(text)
        assert ids == {item.id}
        return [item.id]

    case = frozen.cases[0]
    sample = replace(frozen, cases=(case,))
    output = challenge.run_guides(
        sample,
        Retriever(snap.passages, dense),
        make_lookup(tmp_path, snap, dense),
        snap.revision,
        {},
    )
    assert len(output) == 3 and all(r["passed"] for r in output)
    assert seen[::2] == [REQUESTS["upi-person"].query] * 3
    assert seen[1::2] == list(case.prompts)
    assert all(r["raw"]["rank"]["hybrid"] == 1 for r in output)
    assert case.prompts[0] not in json.dumps(output)
