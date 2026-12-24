"""An opt-in vocabulary trial. The Phase 4D default and the intake desk stay frozen."""

import re

from .retrieval import normalize
from .vocabulary import concepts, matches

# Each pattern may refine only these existing clues. Keep escalation, compensation,
# conflicting channel evidence and explicit requests ahead of generic incident words.
_ADDITIONS = {
    "atm": (
        (
            "escalation",
            ("complaint", None),
            r"(?:complaint|dispute).{0,42}(?:unanswered|no (?:reply|response))|"
            r"(?:शिकायत|विवाद).{0,36}(?:जवाब|उत्तर).{0,10}नहीं|"
            r"(?:complaint|shikayat).{0,32}(?:reply|jawab) (?:nahi|nhi)",
        ),
        (
            "timing",
            ("dispense", None),
            r"\bby (?:what|which) (?:day|date)\b|\blast date\b|आखिरी तारीख|आख़िरी तारीख|किस तारीख तक|kis tarikh tak",
        ),
        (
            "complaint",
            ("dispense", None),
            r"\b(?:open|file|register|raise|log) (?:an? |my )?(?:case|dispute|ticket)\b",
        ),
        (
            "dispense",
            (None,),
            r"\b(?:paid|pay|spat|spit|gave|gives) (?:out )?nothing\b|\bno (?:bills|banknotes)\b",
        ),
    ),
    "kyc": (
        (
            "receipt",
            (None,),
            r"\b(?:receiving|stamped copy|submission slip|confirmation slip)\b|प्राप्ति पत्र|जमा की पर्ची",
        ),
    ),
}
_BROWSER = re.compile(r"\bbrowser\b|ब्राउज़र|ब्राउजर|चेकआउट|\bcheckout page\b")
_BETWEEN = re.compile(r"दो कार्डों? के बीच|एक कार्ड से दूसरे|\bbetween (?:two |my )?cards\b")


def trial_concepts(query: str, topic: str | None) -> tuple[str, ...]:
    original = concepts(query, topic)
    text = normalize(query)
    if topic == "cards":
        # Never turn simultaneous card channels into a single confirmed channel.
        signals = set(matches(text, topic))
        if _BROWSER.search(text):
            signals.add("online")
        if _BETWEEN.search(text):
            signals.add("transfer")
        return tuple(signals) if len(signals) == 1 else ()
    for name, allowed, pattern in _ADDITIONS.get(topic, ()):
        if (original[0] if original else None) in allowed and re.search(pattern, text):
            return (name,)
    return original
