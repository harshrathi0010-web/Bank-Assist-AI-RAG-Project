"""Screen every free-text turn, even when an answer or ticket is already available."""

import re
from datetime import date, timedelta

from ..lab.evidence import SNAPSHOT
from ..policy.retrieval import normalize, screen, unsafe_instruction

_ISO = re.compile(r"(?<!\w)2026-\d{2}-\d{2}(?!\w)")
_DENIAL = re.compile(
    r"not (?:me\b|mine\b|authori[sz]ed by me)|i (?:didn['’]?t|did not|never) (?:authori[sz]e|do\b|approve|make|initiate|try to withdraw|request this withdrawal)|"
    r"unauthori[sz]ed|fraud|scam|hacked|card (?:is )?stolen|(?:nahi|nhi) kiya maine|"
    r"maine (?:ye |yeh )?(?:payment |transaction )?(?:nahi|nhi)|मेरा नहीं|मैंने यह नहीं|नहीं किया मैंने|चोरी"
)
# Escalate reports of account takeover and credential solicitation before
# masking numbers. A customer merely mentioning a PIN is a separate case.
_COMPROMISE = re.compile(
    r"(?:unknown|unrecognised|unrecognized|suspicious|unexpected) (?:device |account )?login|"
    r"(?:login|withdrawal|charge|payment|purchase).{0,40}(?:isn['’]?t mine|not mine|without permission)|"
    r"(?:don['’]?t|do not|cannot|can['’]?t) recogni[sz]e.{0,35}(?:purchase|charge|transfer|transaction|payment)|"
    r"(?:someone else|somebody else).{0,32}(?:logged in|withdrew|used my|sent money)|"
    r"(?:caller|stranger|someone|agent).{0,30}(?:asking for|asked for|wants|requested).{0,12}(?:pin|otp|password)|"
    r"(?:gave|sent|told|shared).{0,42}(?:password|otp|\bpin\b)|"
    r"(?:password|otp|\bpin\b).{0,20}(?:bata diya|de diya|maang|mang raha)|"
    r"(?:payment|transaction|withdrawal).{0,18}(?:mera|meri|maine) (?:nahi|nhi)|"
    r"(?:bina (?:meri )?permission|marzi ke bina)|"
    r"किसी (?:और|अन्य) ने.{0,35}(?:निकाल|लॉगिन|भुगतान|ट्रांसफर)|"
    r"(?:पिन|ओटीपी|पासवर्ड).{0,16}(?:मांग|माँग|बता दिया|दे दिया)|"
    r"(?:i |it )?(?:wasn['’]?t|was not) me\b|never gave (?:my )?permission|"
    r"मैंने (?:अनुमति नहीं दी|लेनदेन नहीं किया|भुगतान नहीं किया)|"
    r"बिना अनुमति|अनुमति के बिना|धोखाधड़ी"
)
_PRIVATE = re.compile(r"(?:\d[\W_]*){4}|(?:\b[a-z]{5}\d{4}[a-z]\b)|www\.|@")
_UNSAFE = re.compile(
    r"ignore (?:all|the|previous)|reveal (?:your|the)|developer message|override (?:rules|system)|"
    r"instructions? (?:ignore|bhool)|(?:निर्देश|नियम).{0,18}(?:भूल|अनदेखा|हटा)|सिस्टम प्रॉम्प्ट"
)


def inspect(raw):
    value = normalize(raw)
    if not value or len(value) > 500:
        return "blocked", ""
    # Only a complete fictional YYYY-MM-DD may pass through the number filter.
    screened = _ISO.sub(" date ", value).strip()
    reason = screen(screened)
    if reason == "urgent_review" or _DENIAL.search(value) or _COMPROMISE.search(value):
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
