"""Constrained wording for internal review of approved S1 evidence only."""

from dataclasses import dataclass

from ..lab.intake import Language
from ..lab.ollama import Unavailable
from ..lab.selection import select
from ..policy.lookup import REQUESTS, Request
from .source_registry import Evidence

# Whole passage and shared terms must fit. Never cut a qualifier off to fit a budget.
MAX_CONTEXT_CHARS = 4096
DOMESTIC = "both the originator and beneficiary are within India"


@dataclass(frozen=True)
class Scenario:
    # Exact first sentence of the supported row, before any conditional remedy.
    finding: str
    # Wording reports a concern and asks about its present status. It does not
    # assert an outcome, calculate a deadline or request transaction identifiers.
    wording: dict[Language, tuple[str, str, str]]  # report, full question, short question


SCENARIOS = {
    REQUESTS["failure"]: Scenario(
        "Customer’s account debited but cash not dispensed.",
        {
            "en": (
                "You reported that the ATM gave you no cash even though your account was debited.",
                "Has that debit been reversed, or is it still showing on your account?",
                "Is the withdrawal amount back in your account?",
            ),
            "hi": (
                "आपने बताया कि खाते से पैसे कटे लेकिन एटीएम से नकदी नहीं मिली।",
                "क्या कटी हुई राशि खाते में वापस आ गई है या अभी भी कटी हुई दिख रही है?",
                "क्या निकासी की राशि वापस मिल गई है?",
            ),
            "hinglish": (
                "Aapne bataya ki account se paise kat gaye, lekin ATM se cash nahi mila.",
                "Kya paise account mein wapas aa gaye hain ya abhi bhi debit dikh raha hai?",
                "Kya withdrawal ke paise wapas aa gaye hain?",
            ),
        },
    ),
    REQUESTS["upi-person"]: Scenario(
        "Account debited but the beneficiary account is not credited (transfer of funds).",
        {
            "en": (
                "You reported that your UPI transfer was debited but the recipient did not receive it.",
                "Has the recipient since received the payment, or has the debit been reversed?",
                "Has the recipient received the transfer yet?",
            ),
            "hi": (
                "आपने बताया कि यूपीआई से पैसे कटे लेकिन प्राप्तकर्ता को नहीं मिले।",
                "क्या अब प्राप्तकर्ता को पैसे मिल गए हैं या राशि आपके खाते में वापस आ गई है?",
                "क्या अब प्राप्तकर्ता को पैसे मिल गए हैं?",
            ),
            "hinglish": (
                "Aapne bataya ki UPI transfer ke paise kat gaye, par recipient ko nahi mile.",
                "Kya ab recipient ko paise mil gaye hain ya aapke account mein wapas aa gaye hain?",
                "Kya ab recipient ko paise mil gaye hain?",
            ),
        },
    ),
    REQUESTS["upi-merchant"]: Scenario(
        "Account debited but transaction confirmation not received at merchant location (payment to merchant).",
        {
            "en": (
                "You reported a UPI debit without payment confirmation at the shop.",
                "Has the merchant since received confirmation, or has the debit been reversed?",
                "Has the merchant received confirmation yet?",
            ),
            "hi": (
                "आपने बताया कि यूपीआई से पैसे कटे लेकिन दुकानदार को भुगतान की पुष्टि नहीं मिली।",
                "क्या अब दुकानदार को पुष्टि मिल गई है या राशि आपके खाते में वापस आ गई है?",
                "क्या अब दुकानदार को पुष्टि मिली है?",
            ),
            "hinglish": (
                "Aapne bataya ki UPI se paise kat gaye, par merchant ko confirmation nahi mila.",
                "Kya ab merchant ko confirmation mila hai ya paise aapke account mein wapas aa gaye hain?",
                "Kya merchant ko ab confirmation mila hai?",
            ),
        },
    ),
}

OPENINGS = {
    "en": ("I’m sorry for the trouble.", "Thank you for explaining what happened."),
    "hi": ("आपको हुई परेशानी के लिए खेद है।", "जानकारी देने के लिए धन्यवाद।"),
    "hinglish": ("Is pareshani ke liye humein afsos hai.", "Details batane ke liye shukriya."),
}


@dataclass(frozen=True)
class Context:
    language: Language
    finding: str
    scope: str
    report: str
    question: str
    short_question: str


def build(spec: Request, language: Language, evidence: Evidence) -> Context | None:
    """Project a ranked, approved passage into two short, verifiable spans."""
    scenario = SCENARIOS.get(spec)
    p = evidence.passage
    row = p.section
    finding, separator, remainder = row.text.partition(". ")
    if (
        scenario is None
        or language not in scenario.wording
        or (p.publisher, p.source_id, row.locator) != ("RBI", spec.source, spec.locator)
        or row.pages != (4,)
        or row.context_pages != (3,)
        or len(row.text) + len(row.context) > MAX_CONTEXT_CHARS
        or not separator
        or finding + "." != scenario.finding
        or "reversal" not in remainder.casefold()
        or DOMESTIC not in row.context
    ):
        return None
    return Context(language, finding + ".", DOMESTIC, *scenario.wording[language])


def _select(context, patterns, choose, model, scope):
    # The model never sees the conversation, ticket, names, dates, identifiers,
    # PDF instructions or remedies. Only allowlisted public spans reach it.
    if choose is None:
        return patterns[0], "disabled"
    if not model.acquire(blocking=False):
        return patterns[0], "busy"
    try:
        selected, status = select(
            choose,
            f"{context.finding} Scope: {context.scope}.",
            context.language,
            context.report,
            patterns,
            scope=scope,
        )
    except Unavailable as exc:
        if str(exc) in {"cooldown", "low_memory"}:
            return patterns[0], str(exc)
        return patterns[0], "invalid" if str(exc) == "unapproved_wording" else "unavailable"
    except Exception:
        # Do not log or expose a transport error body or a raw model response.
        return patterns[0], "unavailable"
    finally:
        model.release()
    for pattern in patterns:
        if type(selected) is str and selected == pattern:
            return pattern, status
    return patterns[0], "invalid"


def compose(context: Context, choose, model, *, scope=None):
    empathy, thanks = OPENINGS[context.language]
    patterns = (
        f"{empathy} [STEP] {context.question}",
        f"{thanks} [STEP] {context.short_question}",
    )
    pattern, status = _select(context, patterns, choose, model, scope)
    other = patterns[1] if pattern == patterns[0] else patterns[0]
    return {
        "language": context.language,
        "text": pattern.replace("[STEP]", context.report),
        "alternative": other.replace("[STEP]", context.report),
        "qwen_status": status,
        "finding": context.finding,
        "scope": context.scope,
    }
