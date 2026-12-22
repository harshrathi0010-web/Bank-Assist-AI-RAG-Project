"""Phase 3A. Only fixed fictional cases and versioned demo steps can produce drafts."""

from collections.abc import Callable
from dataclasses import dataclass

from .fixtures import BY_ID
from .ranking import stop_reason

OPENINGS = ("Thank you for explaining.", "I understand why this is concerning.")
SAFETY_SOURCE = (
    "https://rbi.org.in/financialeducation/FLW2026/English/"
    "69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf#page=1"
)


@dataclass(frozen=True)
class Case:
    query: str
    facts: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    required: frozenset[str]
    team: str
    step: str


# Facts simulate separate operator confirmations. Never infer them from a similar passage.
CASES = {
    "atm": Case("ATM se paise nahi nikle", ("authorised", "no_cash")),
    "atm-debited": Case("ATM se paise nahi nikle", ("authorised", "no_cash", "debited")),
    "upi": Case("My UPI payment was debited", ("authorised", "debited")),
    "upi-person": Case(
        "My UPI transfer to a friend was debited but she received nothing",
        ("authorised", "debited", "person", "no_credit"),
    ),
    "upi-shop": Case(
        "The shop did not get confirmation for my UPI QR payment",
        ("authorised", "debited", "merchant", "no_confirmation"),
    ),
    "card": Case(
        "My card was declined at the shop checkout",
        ("authorised", "declined", "no_debit"),
    ),
    "kyc": Case("I moved home and want to update my KYC address", ("address_change",)),
    "fraud": Case("I shared my OTP after a KYC message and saw an unknown debit", ("kyc_link",)),
    "partial": Case("I got only half the cash at the ATM", ("partial_cash",)),
    "billing": Case("Credit card ka agla bill kab banega", ("billing_date",)),
}

# A fictional playbook. Retrieval cannot grant access to other topics or real source records.
VERSION = "demo-v1"
RULES = {
    "ATM-01": Rule(
        frozenset({"authorised", "no_cash", "debited"}),
        "ATM support",
        "Please ask ATM support to review the withdrawal where you saw a debit but received no cash.",
    ),
    "UPI-01": Rule(
        frozenset({"authorised", "debited", "person", "no_credit"}),
        "UPI transfers",
        "Please ask the transfers team to check the UPI payment that your recipient has not received.",
    ),
    "UPI-02": Rule(
        frozenset({"authorised", "debited", "merchant", "no_confirmation"}),
        "Merchant payments",
        "Please ask the merchant payments team to check the missing UPI payment confirmation.",
    ),
    "CARD-02": Rule(
        frozenset({"authorised", "declined", "no_debit"}),
        "Card support",
        "Please ask card support to review the declined purchase.",
    ),
    "KYC-01": Rule(
        frozenset({"address_change"}),
        "KYC support",
        "Please ask KYC support which address update process applies to you.",
    ),
}


def decision(notes: dict, route: str, reason: str, team: str, text: str | None = None) -> dict:
    return {
        "synthetic_only": True,
        "human_review_required": True,
        "route": route,
        "draft": text,
        "review": {**notes, "reason": reason, "team": team},
    }


def review_case(
    name: str,
    retrieve: Callable[[str], dict],
    choose: Callable[[str, tuple[str, str]], str] | None = None,
    *,
    urgent: bool = False,
) -> dict:
    return review(name, CASES[name], retrieve, choose, urgent=urgent)


def review(
    name: str,
    case: Case,
    retrieve: Callable[[str], dict],
    choose: Callable[[str, tuple[str, str]], str] | None = None,
    *,
    urgent: bool = False,
    evidence_check: Callable[[str], tuple[dict | None, str | None]] | None = None,
) -> dict:
    """Share the same safety checks and locked wording with the structured intake."""
    notes = {"case": name, "facts": list(case.facts), "wording": "fixed", "evidence": None}

    stop = "urgent_review" if urgent else stop_reason(case.query)
    if stop == "urgent_review":
        notes["reference"] = SAFETY_SOURCE
        return decision(
            notes,
            "urgent",
            "manual" if urgent else stop,
            "Fraud response",
            "Report financial fraud immediately by calling 1930 or visiting cybercrime.gov.in. "
            "Keep your PIN, password and one-time codes private.",
        )
    if stop == "clarify_payment_type":
        return decision(
            notes, "clarify", stop, "Payments", "Was this UPI payment to a person or a merchant?"
        )
    if stop:
        return decision(notes, "refer", stop, "Specialist review")
    if "no_cash" in case.facts and "debited" not in case.facts:
        return decision(
            notes,
            "clarify",
            "debit_unknown",
            "ATM support",
            "Does your account show a debit for this ATM withdrawal?",
        )

    try:
        response = retrieve(case.query)
    except (OSError, ImportError, ValueError, RuntimeError):
        notes["check"] = "Check the lab installation and run 'lab setup'."
        return decision(notes, "refer", "retrieval_unavailable", "Specialist review")
    hits = response.get("rankings", {}).get("hybrid", [])
    if response.get("status") != "synthetic_only" or not hits:
        return decision(notes, "refer", "no_eligible_match", "Specialist review")
    key = hits[0]
    notes["top_match"] = key
    card, rule = BY_ID.get(key), RULES.get(key)
    if not rule or not card or card.source_id != "SYNTHETIC" or card.edition != VERSION:
        return decision(notes, "refer", "unsupported_source_or_rule", "Specialist review")
    if rule.required != frozenset(case.facts):
        return decision(notes, "refer", "facts_do_not_match", "Specialist review")

    notes["evidence"] = {
        "fixture": card.url,
        "title": card.title,
        "description": card.section.text,
        "rule": f"{VERSION}/{key}",
        "locked_step": rule.step,
    }
    if evidence_check is not None:
        citation, problem = evidence_check(key)
        if problem or not citation:
            notes["evidence"] = None
            return decision(notes, "refer", problem or "missing_citation", "Specialist review")
        notes["evidence"]["handbook"] = citation
    opening = OPENINGS[0]
    if choose is not None:
        # Isolate errors at the optional model boundary. Never use model text as a reply.
        try:
            choice = choose(card.title, OPENINGS)
            opening = {"A": OPENINGS[0], "B": OPENINGS[1]}[choice]
            notes["wording"] = f"local_choice_{choice}"
        except Exception:
            notes["wording"] = "fixed_fallback"
    return decision(notes, "guide", "matched_demo_rule", rule.team, f"{opening} {rule.step}")
