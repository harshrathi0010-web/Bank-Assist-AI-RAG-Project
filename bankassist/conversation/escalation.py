"""A ticket can contain only a confirmed category and supported structured fields."""

from ..platform.assistance import ISSUES
from .query_builder import build

# These confirmed scenarios have both the debit facts and a channel-specific
# counterpart in the PDF research collection. A decline alone is insufficient.
PDF_INTENTS = {"atm": "failure", "person": "upi-person", "merchant": "upi-merchant"}


def allow_scope(dialogue):
    return dialogue.issue in PDF_INTENTS and build(dialogue) is not None


def preview(dialogue):
    facts = dialogue.facts
    issue = dialogue.issue
    if issue not in ISSUES:
        issue = "other"
    payment = issue in {"atm", "person", "merchant", "card", "partial", "pending", "duplicate"}
    return {
        "issue": issue,
        "language": dialogue.language,
        "incident": facts.get("incident"),
        "authorised": facts.get("authorised", "unknown") if payment else "unknown",
        "debit": facts.get("debit", "unknown") if payment else "unknown",
        "domestic": payment and facts.get("domestic") == "yes",
    }
