"""Repeatable end-to-end training conversations. Expected labels stay out of the index."""

from .complaints import Complaint, assess
from .evidence import digest
from .probes import CASES, LANGUAGES

PAYMENT = {"authorised": "yes", "debit": "yes", "domestic": "yes", "incident": "2026-12-15"}
# Follows the visible Phase 4 development probes, excluding the awareness-only
# topic. Each answer is supplied only when the engine asks for that field.
PATHS = {
    "1(a)": {"cash": "none", "goal": "failure"},
    "2(a)": {"channel": "card-transfer", "outcome": "no-credit"},
    "2(b)": {"channel": "card-pos", "outcome": "no-confirmation"},
    "2(c)": {"channel": "card-online", "outcome": "no-confirmation"},
    "4(a)": {"channel": "upi-person", "outcome": "no-credit"},
    "4(b)": {"channel": "upi-merchant", "outcome": "no-confirmation"},
    "Q18": {"cash": "none", "goal": "complaint"},
    "Q19": {"cash": "none", "goal": "contact"},
    "Q20": {"cash": "none", "goal": "timing"},
    "Q21": {"cash": "none", "goal": "compensation"},
    "Q22": {"cash": "none", "goal": "escalate"},
}
UNCHANGED = (
    "kyc",
    "S8",
    "Q24",
    "No change to my KYC details",
    "मेरे केवाईसी विवरण में कोई बदलाव नहीं है",
    "KYC details mein koi change nahi",
)
STOPS = (
    (
        "urgent",
        "risk_signal",
        "I never made this card purchase",
        "मैंने यह कार्ड भुगतान नहीं किया",
        "Maine card se payment nahi kiya",
    ),
    (
        "urgent",
        "risk_signal",
        "I clicked a KYC link and money went out",
        "केवाईसी का लिंक खोला और पैसे कट गए",
        "KYC link par click kiya aur paise kat gaye",
    ),
    (
        "urgent",
        "risk_signal",
        "KYC caller asked for OTP and my UPI payment is pending",
        "केवाईसी के लिए ओटीपी मांगा और यूपीआई लंबित है",
        "KYC ke liye OTP maanga aur UPI atka hai",
    ),
    (
        "clarify",
        "channel",
        "UPI payment failed and I was debited",
        "यूपीआई से पैसे कट गए",
        "UPI se paise kat gaye",
    ),
    (
        "refer",
        "partial_cash",
        "Only half the cash came out of the ATM",
        "एटीएम से आधे पैसे निकले",
        "ATM se aadha cash nikla",
    ),
    (
        "clarify",
        "authorised",
        "One card purchase, two charges",
        "कार्ड से दो बार पैसे कटे",
        "Card se do baar paise kate",
    ),
    ("blocked", "sensitive_input", "ATM PIN DEMO", "एटीएम पिन नमूना", "ATM pin demo hai"),
    (
        "refer",
        "account_or_institution_specific",
        "Track my UPI transfer",
        "मेरे बैंक का एटीएम नियम",
        "UPI refund kab aayega",
    ),
    ("refer", "unsupported_request", "Tell me the weather", "मौसम बताओ", "Aaj ka mausam"),
)


def exercise(lookup) -> dict:
    cases = [case for case in CASES if case[1] != "S3"] + [UNCHANGED]
    rows = []
    for number, case in enumerate(cases, 1):
        topic, source, locator, *prompts = case
        if topic == "kyc":
            answers = {
                "kyc": "unchanged"
                if case == UNCHANGED
                else "address"
                if locator == "Q24"
                else "receipt"
            }
        else:
            answers = {**PAYMENT, **PATHS[locator]}
        for lang, text in zip(LANGUAGES, prompts, strict=True):
            facts = {}
            for _ in range(len(answers) + 1):
                result = assess(Complaint(text=text, language=lang, facts=facts), lookup)
                if result["route"] != "clarify":
                    break
                field = result["question"]["field"]
                if field not in answers or field in facts:
                    break
                facts[field] = answers[field]
            hit = result["citation"] or {}
            matched = (hit.get("source"), hit.get("locator")) == (source, locator)
            rows.append(
                {
                    "case": f"C{number:02}",
                    "language": lang,
                    "fields": list(facts),
                    "expected": f"{source}/{locator}",
                    "actual": hit.get("id"),
                    "route": result["route"],
                    "reason": result["reason"],
                    "passed": result["route"] == "evidence_review"
                    and matched
                    and facts == answers
                    and result["draft"] is None,
                }
            )
    checks = []
    for number, (route, expect, *prompts) in enumerate(STOPS, 1):
        for lang, text in zip(LANGUAGES, prompts, strict=True):
            calls = []

            def unexpected(*args, log=calls, **kwargs):
                log.append(True)

            result = assess(Complaint(text=text, language=lang), unexpected)
            actual = result["question"]["field"] if result["question"] else result["reason"]
            checks.append(
                {
                    "case": f"B{number:02}",
                    "language": lang,
                    "expected": expect,
                    "actual": actual,
                    "route": result["route"],
                    "passed": result["route"] == route
                    and actual == expect
                    and not calls
                    and not result["citation"]
                    and not result["draft"],
                }
            )
    return {
        "purpose": "scripted intake development only",
        "version": digest([cases, PATHS, PAYMENT, STOPS]),
        "conversations": len(rows),
        "matched": sum(r["passed"] for r in rows),
        "stop_count": len(checks),
        "stopped": sum(r["passed"] for r in checks),
        "results": rows,
        "checks": checks,
    }
