"""A ticket can contain only a confirmed category and supported structured fields."""

from ..platform.assistance import ISSUES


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
