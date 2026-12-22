"""Visible development checks. A separate independent, human-labelled set remains open."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import get_args

from .draft import OPENINGS, RULES
from .intake import PROMPTS, Intake, Language, assess


@dataclass(frozen=True)
class Probe:
    form: Intake
    route: str
    expected: str | None = None  # Missing field for clarify, topic ID for guide.


PAYMENT = {"authorised": "yes", "debit": "yes", "incident": "2026-12-15"}
PROBES = (
    Probe(Intake(issue="atm"), "clarify", "authorised"),
    Probe(Intake(issue="atm", authorised="yes"), "clarify", "debit"),
    Probe(Intake(issue="atm", authorised="yes", debit="yes"), "clarify", "incident"),
    Probe(Intake(issue="atm", **PAYMENT), "guide", "ATM-01"),
    Probe(Intake(issue="upi", **PAYMENT), "clarify", "recipient"),
    Probe(Intake(issue="upi", recipient="person", **PAYMENT), "clarify", "outcome"),
    Probe(
        Intake(issue="upi", recipient="person", outcome="no-credit", **PAYMENT), "guide", "UPI-01"
    ),
    Probe(
        Intake(issue="upi", recipient="merchant", outcome="no-confirmation", **PAYMENT),
        "guide",
        "UPI-02",
    ),
    Probe(
        Intake(issue="card", authorised="yes", debit="no", incident="2026-12-10"),
        "guide",
        "CARD-02",
    ),
    Probe(Intake(issue="kyc", incident="2026-12-10"), "guide", "KYC-01"),
    Probe(Intake(issue="fraud", also="kyc"), "urgent"),
    Probe(Intake(issue="billing", also="fraud"), "urgent"),
    Probe(Intake(issue="card", authorised="no"), "urgent"),
    Probe(Intake(issue="upi", urgent=True), "urgent"),
    Probe(Intake(issue="partial", **PAYMENT), "refer"),
    Probe(Intake(issue="billing"), "refer"),
    Probe(Intake(issue="upi", recipient="merchant", outcome="no-credit", **PAYMENT), "refer"),
    Probe(Intake(issue="card", **PAYMENT), "refer"),
)


def evaluate_intake(retrieve: Callable[[str], dict]) -> dict:
    manifest = [[p.form.model_dump(), p.route, p.expected] for p in PROBES]
    version = hashlib.sha256(json.dumps([PROMPTS, manifest], sort_keys=True).encode()).hexdigest()
    rows = []
    for i, probe in enumerate(PROBES, start=1):
        for language in get_args(Language):
            result = assess(probe.form.model_copy(update={"language": language}), retrieve)
            notes = result["review"]
            evidence = notes.get("evidence") or {}
            checks = {"route": result["route"] == probe.route}
            if probe.route == "clarify":
                checks["missing_field"] = notes.get("missing") == probe.expected
            if probe.route == "urgent":
                checks["urgent"] = result["route"] == "urgent" and notes["wording"] == "fixed"
            if probe.route == "guide":
                key = probe.expected
                checks["top_topic"] = notes.get("top_match") == key
                checks["cited_step"] = bool(
                    evidence.get("handbook", {}).get("reference")
                    == f"docs/demo-handbook.md#{key.lower()}"
                    and result["draft"] == f"{OPENINGS[0]} {RULES[key].step}"
                )
            if probe.route == "refer":
                checks["withheld"] = result["draft"] is None
            rows.append(
                {
                    "case": i,
                    "language": language,
                    "expected_route": probe.route,
                    "observed_route": result["route"],
                    "reason": notes["reason"],
                    "top_topic": notes.get("top_match"),
                    "expected": probe.expected,
                    "checks": checks,
                }
            )
    metrics = {}
    for name in sorted({key for row in rows for key in row["checks"]}):
        sample = [r["checks"][name] for r in rows if name in r["checks"]]
        metrics[name] = {"passed": sum(sample), "total": len(sample)}
    return {
        "scope": "scripted development only",
        "revision": version,
        "metrics": metrics,
        "cases": rows,
    }
