"""Phase 3B. Operator-confirmed fields for fictional incidents, never raw customer text."""

from collections.abc import Callable
from datetime import date
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict

from .draft import Case, decision, review
from .evidence import HANDBOOK, SNAPSHOT, Record, check
from .ranking import stop_reason

Issue = Literal["atm", "upi", "card", "kyc", "billing", "partial", "fraud"]
Answer = Literal["unknown", "yes", "no"]
Recipient = Literal["unknown", "person", "merchant"]
Outcome = Literal["unknown", "no-credit", "no-confirmation", "pending"]
Language = Literal["en", "hi", "hinglish"]


class Intake(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    issue: Issue
    language: Language = "en"
    authorised: Answer = "unknown"
    debit: Answer = "unknown"
    recipient: Recipient = "unknown"
    outcome: Outcome = "unknown"
    # Parse the date after the urgent path so a bad date cannot delay a safety response.
    incident: str | None = None
    urgent: bool = False
    also: Issue | None = None


# Fixed multilingual development examples. The form never sends field values to the encoder.
PROMPTS = {
    "atm": (
        "ATM withdrawal completed without dispensing any notes",
        "एटीएम से निकासी में मुझे नकद नहीं मिला",
        "ATM se paise nahi nikle",
    ),
    "person": (
        "My friend never received the money I transferred via UPI",
        "यूपीआई से मेरे दोस्त के खाते में पैसे नहीं पहुंचे",
        "UPI se dost ko bheje the lekin usko paise mile hi nahi",
    ),
    "merchant": (
        "A shop is waiting for confirmation of my UPI QR purchase",
        "दुकान पर यूपीआई भुगतान की पुष्टि नहीं मिली",
        "Dukaan ke QR par UPI kiya par merchant ko confirmation nahi aaya",
    ),
    "card": (
        "The checkout terminal rejected my payment card",
        "दुकान की मशीन ने मेरा कार्ड भुगतान अस्वीकार किया",
        "Checkout par mera card decline ho gaya tha",
    ),
    "kyc": (
        "How can I change my residential address on the KYC record?",
        "मकान बदलने पर केवाईसी में नया पता कैसे दर्ज करूं",
        "Ghar badla hai ab KYC par address update karna hai",
    ),
    "fraud": (
        "A KYC caller asked for a code and now there is an unknown debit",
        "केवाईसी के नाम पर मेरी अनुमति के बिना पैसे काटे गए",
        "KYC ke liye OTP de diya aur account se paise kat gaye",
    ),
    "upi": ("UPI payment problem", "यूपीआई भुगतान की समस्या", "UPI mein problem hai"),
    "billing": ("Credit card statement date", "कार्ड का बिल कब आएगा", "Card bill ki date kya hai"),
    "partial": ("ATM gave half the cash", "एटीएम से आधे पैसे मिले", "ATM ne aadha cash diya"),
}


def register(actions) -> None:
    parser = actions.add_parser("intake", help="Review a fictional issue using confirmed facts")
    parser.add_argument("issue", choices=get_args(Issue))
    parser.add_argument("--authorised", choices=get_args(Answer), default="unknown")
    parser.add_argument("--debit", choices=get_args(Answer), default="unknown")
    parser.add_argument("--recipient", choices=get_args(Recipient), default="unknown")
    parser.add_argument("--outcome", choices=get_args(Outcome), default="unknown")
    parser.add_argument("--incident", help="Simulated date YYYY-MM-DD, snapshot 2026-12-21")
    parser.add_argument("--language", choices=get_args(Language), default="en")
    parser.add_argument("--also", choices=get_args(Issue), help="Secondary issue for follow-up")
    parser.add_argument("--urgent", action="store_true")
    parser.add_argument(
        "--llm", action="store_true", help="Use the optional local greeting selector"
    )
    actions.add_parser("evaluate-intake", help="Check multilingual intake development scenarios")


def assess(
    form: Intake,
    retrieve: Callable[[str], dict],
    choose: Callable | None = None,
    *,
    records: tuple[Record, ...] = HANDBOOK,
) -> dict:
    issue = form.issue
    language = get_args(Language).index(form.language)
    query = PROMPTS[issue][language]
    issues = list(dict.fromkeys(x for x in (issue, form.also) if x))
    notes = {
        "case": issue,
        "facts": [],
        "wording": "fixed",
        "evidence": None,
        "snapshot": SNAPSHOT.isoformat(),
        "language": form.language,
        "inputs": form.model_dump(exclude={"incident"}),
        "follow_up": issues[1:],
    }

    def ask(field: str, question: str) -> dict:
        return decision({**notes, "missing": field}, "clarify", "missing_fact", "Intake", question)

    def refer(reason: str, team: str = "Specialist review") -> dict:
        return decision(notes, "refer", reason, team)

    if (
        form.urgent
        or form.authorised == "no"
        or "fraud" in issues
        or stop_reason(query) == "urgent_review"
    ):
        notes["follow_up"] = [i for i in issues if i != "fraud"]
        if issue == "fraud" and "kyc" not in notes["follow_up"]:
            notes["follow_up"].append("kyc")
        urgent = review(issue, Case(query, ()), retrieve, urgent=True)
        urgent["review"] = {**notes, **urgent["review"]}
        if not form.urgent:
            urgent["review"]["reason"] = (
                "unauthorised" if form.authorised == "no" else "fraud_signal"
            )
        return urgent

    if issue != "upi" and (form.recipient != "unknown" or form.outcome != "unknown"):
        return refer("conflicting_fields")
    if issue == "kyc" and (form.authorised != "unknown" or form.debit != "unknown"):
        return refer("conflicting_fields")
    if issue == "billing":
        return refer("billing_policy_unavailable", "Card support")
    if form.authorised == "unknown" and issue != "kyc":
        return ask("authorised", "Did you authorise this transaction?")
    if issue == "partial":
        return refer("partial_dispense", "ATM disputes")

    facts = notes["facts"]
    if issue == "kyc":
        facts.append("address_change")
    else:
        facts.append("authorised")
        if issue == "upi":
            if form.recipient == "unknown":
                return ask("recipient", "Was this UPI payment to a person or a merchant?")
            if form.outcome == "unknown":
                return ask("outcome", "What payment outcome did the recipient or merchant report?")
            if form.outcome == "pending":
                return refer("pending_payment", "Payments")
            if (form.recipient, form.outcome) not in {
                ("person", "no-credit"),
                ("merchant", "no-confirmation"),
            }:
                return refer("conflicting_fields", "Payments")
            query = PROMPTS[form.recipient][language]
            facts.extend([form.recipient, form.outcome.replace("-", "_")])
        elif issue == "atm":
            facts.append("no_cash")
        elif issue == "card":
            facts.append("declined")
        if form.debit == "unknown":
            return ask("debit", "Does your account show a debit for this transaction?")
        facts.append("debited" if form.debit == "yes" else "no_debit")
        required_debit = "no" if issue == "card" else "yes"
        if form.debit != required_debit:
            return refer("unsupported_debit_state")

    if not form.incident:
        return ask("incident", "On what date did this happen?")
    try:
        incident = date.fromisoformat(form.incident)
    except ValueError:
        return ask("incident", "What was the date in YYYY-MM-DD format?")
    if incident.isoformat() != form.incident or incident > SNAPSHOT:
        return ask("incident", "What was the incident date on or before 2026-12-21?")
    notes["incident"] = incident.isoformat()
    product = "cards" if issue == "card" else issue

    # The index contains only invented topic descriptions. The handbook is separate and
    # consulted only for an eligible top match. No policy text is in either search branch.
    def citation(key: str):
        return check(key, product, incident, records)

    result = review(issue, Case(query, tuple(facts)), retrieve, choose, evidence_check=citation)
    result["review"] = {**notes, **result["review"]}
    return result
