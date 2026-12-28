"""Screen every free-text turn, even when an answer or ticket is already available."""

import re
from datetime import date, timedelta

from ..lab.evidence import SNAPSHOT
from ..policy.retrieval import normalize, screen, unsafe_instruction

_ISO = re.compile(r"(?<!\w)2026-\d{2}-\d{2}(?!\w)")
_DENIAL = re.compile(
    r"not (?:me\b|mine\b|authori[sz]ed by me)|i (?:didn['’]?t|did not|never) (?:authori[sz]e|do|approve|make)|"
    r"unauthori[sz]ed|fraud|scam|hacked|card (?:is )?stolen|(?:nahi|nhi) kiya maine|"
    r"maine (?:ye |yeh )?(?:payment |transaction )?(?:nahi|nhi)|मेरा नहीं|मैंने यह नहीं|नहीं किया मैंने|चोरी"
)
_PRIVATE = re.compile(r"(?:\d[\W_]*){4}|(?:\b[a-z]{5}\d{4}[a-z]\b)|www\.|@")
_UNSAFE = re.compile(
    r"ignore (?:all|the|previous)|reveal (?:your|the)|developer message|override (?:rules|system)"
)


def inspect(raw):
    value = normalize(raw)
    if not value or len(value) > 500:
        return "blocked", ""
    # Only a complete fictional YYYY-MM-DD may pass through the number filter.
    screened = _ISO.sub(" date ", value).strip()
    reason = screen(screened)
    if reason == "urgent_review" or _DENIAL.search(value):
        return "urgent", ""
    if (
        reason == "sensitive_input"
        or _PRIVATE.search(screened)
        or unsafe_instruction(value)
        or _UNSAFE.search(value)
        or len(_ISO.findall(value)) > 1
    ):
        return "blocked", ""
    return "ok", value


def incident(value):
    day = _ISO.search(value)
    if day:
        try:
            parsed = date.fromisoformat(day[0])
        except ValueError:
            return None
        return parsed.isoformat() if date(2026, 1, 1) <= parsed <= SNAPSHOT else None
    if re.search(r"\b(yesterday|kal)\b|(?<![\w\u0900-\u0963])कल(?![\w\u0900-\u0963])", value):
        return (SNAPSHOT - timedelta(days=1)).isoformat()
    if re.search(r"\b(today|aaj)\b|(?<![\w\u0900-\u0963])आज(?![\w\u0900-\u0963])", value):
        return SNAPSHOT.isoformat()
    return None
