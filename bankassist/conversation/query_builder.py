"""Build a search query only from a confirmed, supported training scenario."""

from datetime import date

from ..lab.evidence import SNAPSHOT

QUERIES = {
    "atm": ("atm", "ATM withdrawal account debited but cash machine dispensed no money"),
    "person": ("upi", "UPI transfer to person debited but beneficiary has no credit"),
    "merchant": ("upi", "UPI merchant QR shop purchase payment confirmation missing after debit"),
    "card": ("cards", "Card declined at shop checkout terminal purchase without account debit"),
    "kyc": ("kyc", "KYC change residential address after moving home"),
}
REQUIRED = {
    "atm": {"cash": "none"},
    "person": {"channel_upi": "upi-person", "outcome_person": "no-credit"},
    "merchant": {"channel_upi": "upi-merchant", "outcome_merchant": "no-confirmation"},
    "card": {"card_issue": "card"},
    "kyc": {"kyc": "address"},
}


def build(dialogue):
    issue = dialogue.issue
    if not dialogue.confirmed or issue not in QUERIES:
        return None
    topic, text = QUERIES[issue]
    facts = dialogue.facts
    expected = {"product": topic, **REQUIRED[issue]}
    if issue != "kyc":
        expected.update(authorised="yes", domestic="yes", debit="no" if issue == "card" else "yes")
        try:
            day = date.fromisoformat(facts.get("incident", ""))
        except (TypeError, ValueError):
            return None
        if not date(2026, 1, 1) <= day <= SNAPSHOT:
            return None
        expected["incident"] = day.isoformat()
    if facts != expected:
        return None
    return topic, text
