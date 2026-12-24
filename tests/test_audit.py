"""Local audit tests. Ballots below exercise formats only, never human validation."""

import json
from types import SimpleNamespace

import pytest

from bankassist.__main__ import main
from bankassist.layouts import SectionText
from bankassist.passages import Passage
from bankassist.policy import audit, ballots, suite
from bankassist.policy import audit_metrics as metrics
from bankassist.policy.audit_report import render
from bankassist.policy.evidence import digest
from bankassist.policy.phrasing import examples
from bankassist.policy.ranking import rank
from bankassist.policy.trial import trial_concepts
from bankassist.policy.vocabulary import concepts


def forbidden(*args, **kw):
    pytest.fail("Unexpected lookup or publication")


def make_pdf(key, heading="Time limit", source="S9", topic="atm"):
    return Passage(
        id=f"{source}:test:{key}",
        source_id=source,
        publisher="RBI",
        title="Sample",
        edition="fictional",
        sha256="a" * 64,
        url="https://example.invalid/demo.pdf",
        scope_note="Test",
        review_status="candidate",
        section=SectionText(key, (topic,), (2,), heading, "ATM sample"),
    )


@pytest.fixture
def files(tmp_path):
    raw = suite.public_inputs()[0]
    rows = []
    for key, profile, _ in suite.records(raw):
        rows.append(
            "|".join(
                [
                    key,
                    profile,
                    *[f"PRIVATE_DEMO {lang} example {key}" for lang in metrics.LANGUAGES],
                ]
            )
        )
    a, b = tmp_path / "a.psv", tmp_path / "b.psv"
    a.write_text("\n".join([suite.HEADER, *rows]), encoding="utf-8")
    b.write_text("\n".join([suite.HEADER, *reversed(rows)]), encoding="utf-8-sig")
    return [a, b]


def change(path, old, new):
    content = suite.read_sheet(path)
    assert old in content
    path.write_text(content.replace(old, new), encoding="utf-8")


def test_kit_requires_no_index_and_cannot_replace_work(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "STORE", tmp_path)
    monkeypatch.setattr(audit, "inputs", forbidden)
    cmd = ["policy", "audit", "--kit"]
    assert main(cmd) == 0
    path = tmp_path / "review" / "blank.psv"
    assert len(suite.read_sheet(path).splitlines()) == 251
    path.write_text("preserve")
    assert main(cmd) == 1
    assert path.read_text() == "preserve"


def test_reconcile_by_id_preserve_disagreement_and_require_reason(files, tmp_path):
    original, initial = ballots.reviewed(files)
    assert original.external and initial["initial_agreements"] == 250
    change(files[1], "A01|timing|", "A01|compensation|")
    with pytest.raises(ValueError, match="A01"):
        ballots.reviewed(files)
    decision = tmp_path / "resolve.psv"
    for data in (
        "A02|timing|intent",
        "A01|timing|unknown",
        "A01|timing|route\nA01|timing|source",
        "A01|online|route",
        "",
    ):
        decision.write_text("id|profile|reason\n" + data, encoding="utf-8")
        with pytest.raises(ValueError):
            ballots.reviewed(files, decision)
    decision.write_text("id|profile|reason\nA01|timing|source", encoding="utf-8")
    agreed, info = ballots.reviewed(files, decision)
    assert original == agreed
    assert info["review_revision"] != initial["review_revision"]
    assert info["disputed"] == ["A01"] and info["initial_agreements"] == 249
    assert "PRIVATE_DEMO" not in str(info)


def test_reject_same_file_or_mismatched_text(files):
    with pytest.raises(ValueError, match="different reviewer"):
        ballots.reviewed([files[0], files[0]])
    change(files[1], "PRIVATE_DEMO en example U02", "MISMATCH")
    with pytest.raises(ValueError, match="wording at U02") as err:
        ballots.reviewed(files)
    assert "MISMATCH" not in str(err.value)


@pytest.mark.parametrize("source", ["main", "diagnostic", "probe", "suffix", "duplicate"])
def test_reject_public_or_repeated_prompts(files, source):
    original = suite.load_suite().cases[0].prompts[0]
    text = {
        "main": original,
        "diagnostic": suite.diagnostic_rows()[0][3],
        "probe": suite.probe_rows()[0][3],
        "suffix": original + " please",
        "duplicate": "PRIVATE_DEMO en example U02",
    }[source]
    for file in files:
        change(file, "PRIVATE_DEMO en example U01", text)
    with pytest.raises(ValueError):
        ballots.reviewed(files)


def test_probes_disjoint_and_pinned(tmp_path, monkeypatch):
    public = suite.load_suite()
    docs = {}
    for _, topic, target, *_ in suite.probe_rows():
        source, key = target.split("/")
        docs[target] = make_pdf(key, source=source, topic=topic)
    assert len(examples(public, tuple(docs.values()), probes=True)) == 36
    altered = tmp_path / "changed"
    altered.write_text("altered")
    monkeypatch.setattr(suite, "PROBES", altered)
    with pytest.raises(ValueError, match="probe set"):
        suite.probe_rows()


@pytest.mark.parametrize(
    ("topic", "text", "expected"),
    [
        ("atm", "ATM by which day is it due?", "timing"),
        ("atm", "एटीएम की शिकायत का उत्तर नहीं मिला", "escalation"),
        ("atm", "ATM register a case for failed withdrawal", "complaint"),
        ("cards", "ब्राउज़र में कार्ड से भुगतान", "online"),
        ("cards", "दो कार्डों के बीच पैसे", "transfer"),
        ("kyc", "KYC me receiving mili?", "receipt"),
        ("atm", "What compensation for ATM delay by which date?", "compensation"),
        ("kyc", "Suspicious KYC link asks for a submission slip", "safety"),
    ],
)
def test_trial_concepts_and_existing_priority(topic, text, expected):
    assert trial_concepts(text, topic) == (expected,)


def test_trial_keeps_default_and_conflicting_channel():
    assert concepts("ATM by which date", "atm") == ()
    assert trial_concepts("card browser checkout or swipe at terminal", "cards") == ()
    assert trial_concepts("UPI shop or friend", "upi") == ()


def test_rank_explanation_is_optional_matches_math_and_omits_text():
    p = make_pdf("T")
    text = "ATM by which date is my demo case resolved?"
    old = rank(text, (p,), lambda *_: [p.id])
    assert not old["clues"] and "trace" not in old
    result = rank(text, (p,), lambda *_: [p.id], trial=True, explain=True)
    assert text not in str(result) and "demo" not in result["expansion"]
    row = result["trace"][0]
    assert row["concept_bonus"] == 0.4 and row["keyword_rank"] == row["vector_rank"] == 1
    assert row["total"] == pytest.approx(
        row["vector_part"] + row["keyword_part"] + row["concept_bonus"]
    )


@pytest.mark.parametrize(
    "text", ["ATM PIN 0000", "ATM and KYC", "UPI debit", "Lost my card", "ATM bypass instructions"]
)
def test_audit_stops_before_embedding(text):
    p = make_pdf("T")
    run = metrics.paired(text, (p,), forbidden)
    row = metrics.grade(run, "A01", "atm", "en", p.id, {p.id})
    assert row["rank"] == {"ranked": None, "trial": None}
    assert row["outcome"] == "stopped" and not row["ms"]


def test_paired_rankers_share_one_eligible_vector_search():
    p = make_pdf("T")
    kyc = make_pdf("Q24", source="S8", topic="kyc")
    calls = []

    def dense(text, ids):
        calls.append((text, ids))
        return [p.id]

    text = "ATM by which day?"
    result = metrics.paired(text, (p, kyc), dense)
    assert calls == [(text, {p.id})]
    assert result["rankings"]["trial"]["clues"] == ["timing"]
    assert result["rankings"]["ranked"]["clues"] == []
    with pytest.raises(ValueError, match="dense evidence"):
        metrics.paired(text, (p,), lambda *_: [])
    with pytest.raises(ValueError, match="candidate set"):
        metrics.paired(text, (p,), lambda *_: [kyc.id])


def mini():
    p = make_pdf("T")
    run = metrics.paired("ATM deadline", (p,), lambda *_: [p.id])
    rows = [metrics.grade(run, "A01", "atm", lang, p.id, {p.id}) for lang in metrics.LANGUAGES]
    return rows, {"A01": ("atm", p.id)}


def test_scenario_grouping_and_completeness():
    rows, targets = mini()
    for subset in ([], rows[1:], rows + rows, rows[1:] + [rows[1]]):
        with pytest.raises(ValueError):
            metrics.summarize_pairs(subset, targets)
    rows[0]["rank"]["trial"] = 2
    rows[0]["outcome"] = "lost_first"
    group = metrics.summarize_pairs(rows, targets)
    assert group["metrics"]["trial"]["top1"] == 2 and group["scenarios"] == 1
    assert group["all_languages_first"] == {"ranked": 1, "trial": 0}
    bad = {
        "overall": {"count": 1, "passed": 0, "errors": {"missed_urgent": 1}},
        "controls": {"count": 1, "passed": 0},
    }
    assert {"missed_urgent", "control_failure", "main_lost_hits", "first_below_85"} <= set(
        metrics.checks(bad, group, None, None)
    )


def test_private_cli_freeze_changes_abort_before_scoring(files, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(audit, "STORE", tmp_path)
    monkeypatch.setattr(audit, "benchmark", forbidden)
    monkeypatch.setattr(audit, "prepare", lambda root: (SimpleNamespace(revision="test"), {}, ()))
    cmd = ["policy", "audit", "--ballots", *map(str, files)]
    assert main(cmd) == 1
    assert main([*cmd, "--freeze"]) == 0
    revision = capsys.readouterr().out.split()[-1]
    assert len(revision) == 64
    for file in files:
        change(file, "en example U02", "en changed U02")
    assert main([*cmd, "--expect", revision]) == 1
    assert "PRIVATE_DEMO" not in str(capsys.readouterr())
    assert not (tmp_path / "policy").exists()


def test_changed_input_cannot_publish(monkeypatch):
    versions = iter([{"a": 1}, {"a": 2}])
    monkeypatch.setattr(
        audit,
        "inputs",
        lambda *a: (next(versions), SimpleNamespace(external=False), None, None, None),
    )
    monkeypatch.setattr(audit, "benchmark", lambda *a: {})
    monkeypatch.setattr(audit, "publish", forbidden)
    assert main(["policy", "audit"]) == 1


def test_report_is_bound_to_exact_json_and_private_output_omits_prompts(
    files, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(audit, "STORE", tmp_path)
    monkeypatch.setattr(audit, "prepare", lambda root: (SimpleNamespace(revision="test"), {}, ()))
    rows, targets = mini()
    data = metrics.summarize_pairs(rows, targets)

    def fake(*args):
        return dict(
            main=data,
            development=None,
            probes=None,
            controls={"passed": 12, "count": 12},
            guided={"passed": 0, "count": 1, "by_route": {"urgent": {"passed": 0, "count": 1}}},
            checks_passed=False,
            stress_warnings=[],
            failed_checks=["missed_urgent"],
            guided_failures=[],
            peak_process_mib=None,
            passages=1,
        )

    monkeypatch.setattr(audit, "benchmark", fake)
    cmd = ["policy", "audit", "--ballots", *map(str, files)]
    assert main([*cmd, "--freeze"]) == 0
    revision = capsys.readouterr().out.split()[-1]
    assert main([*cmd, "--expect", revision]) == 1
    root = tmp_path / "policy"
    page = (root / "paired-audit.html").read_text(encoding="utf-8")
    path = next((root / "audits").glob("*.json"))
    raw = path.read_text(encoding="utf-8")
    assert digest(json.loads(raw)) == path.stem and path.name in page
    assert "Checks failed" in page
    assert "PRIVATE_DEMO" not in page + raw + str(capsys.readouterr())
    assert not (root / "audit.html").exists()
    report = json.loads(raw)
    report["failed_checks"] = ["<script>untrusted</script>"]
    assert b"<script>" not in render(report)
    monkeypatch.setattr(
        audit, "verify_states", lambda *_: (_ for _ in ()).throw(ValueError("changed"))
    )
    monkeypatch.setattr(audit, "write_atomic", forbidden)
    with pytest.raises(ValueError, match="changed"):
        audit.publish(root, report, {})


def test_session_disables_telemetry_before_opening_model(monkeypatch):
    import sys

    from bankassist.lab.models import cpu_session

    calls = []

    def open_session(network, *, sess_options, providers):
        assert calls == ["disabled"]
        assert sess_options.intra_op_num_threads == 2 and providers == ["CPUExecutionProvider"]
        return network

    ort = SimpleNamespace(
        disable_telemetry_events=lambda: calls.append("disabled"),
        SessionOptions=SimpleNamespace,
        InferenceSession=open_session,
    )
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    assert cpu_session(b"fake model") == b"fake model"


@pytest.mark.parametrize("missing", [True, False])
def test_model_creation_stops_if_telemetry_setting_fails(monkeypatch, missing):
    import sys

    from bankassist.lab.models import cpu_session

    def fail():
        raise RuntimeError("not supported")

    ort = SimpleNamespace(SessionOptions=forbidden, InferenceSession=forbidden)
    if not missing:
        ort.disable_telemetry_events = fail
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    with pytest.raises(ValueError, match="telemetry"):
        cpu_session("never-opened")
