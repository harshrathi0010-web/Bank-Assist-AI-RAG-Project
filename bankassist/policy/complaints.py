"""Stateless, fictional intake. Only a controlled intent crosses the search boundary."""

import re
from collections.abc import Callable
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..lab.draft import SAFETY_SOURCE
from ..lab.evidence import SNAPSHOT
from ..lab.intake import Language
from .grounding import present
from .intent import atm_request
from .lookup import locate
from .questions import question
from .retrieval import normalize, scope, screen, unsafe_instruction

Choice = Literal["yes", "no", "unsure"]
QuestionProduct = Literal["upi", "cards", "atm", "kyc", "unsure"]
Channel = Literal[
    "upi-person", "upi-merchant", "card-transfer", "card-online", "card-pos", "unsure"
]
Goal = Literal["failure", "timing", "compensation", "complaint", "contact", "escalate", "unsure"]


class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    product: QuestionProduct | None = None
    channel: Channel | None = None
    authorised: Choice | None = None
    debit: Choice | None = None
    domestic: Choice | None = None
    posted: Choice | None = None
    cash: Literal["none", "partial", "full", "unsure"] | None = None
    outcome: Literal["no-credit", "no-confirmation", "pending", "complete", "unsure"] | None = None
    kyc: Literal["address", "unchanged", "receipt", "other", "unsure"] | None = None
    goal: Goal | None = None
    # Deferred validation means an invalid date never outranks an urgent signal.
    incident: str | None = Field(default=None, max_length=32, repr=False)


class Complaint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    text: str = Field(default="", max_length=500, repr=False)
    language: Language = "en"
    facts: Facts = Field(default_factory=Facts)
    urgent: bool = False
    checked_only: bool = False


TEAMS = {"upi": "Payments", "cards": "Card disputes", "atm": "ATM disputes", "kyc": "KYC support"}
_PARTIAL = re.compile(
    r"partial|half|less cash|short cash|only some|part of the cash|kam cash|aadh[aei]|आध[ेाी]|कम नकद|थोड़े"
)
_DOUBLE = re.compile(r"duplicate|twice|two charges|charged two|double debit|do baar|do bar|दो बार")
_PENDING = re.compile(r"pending|processing|लंबित|अटका|atka")
_RESTRICTED = re.compile(
    r"balance|track my|status of my|my complaint number|approve.{0,12}kyc|"
    r"refund (?:status|kab)|refund aa gaya|bank.s policy|my bank|मेरे बैंक|"
    r"\b(?:sbi|hdfc|icici|axis bank|pnb)\b|international|overseas|विदेश|approval(?! slip)|"
    r"guarantee|refund (?:tracking|tracker)|where is my refund|current status"
)


def hints(text: str) -> dict:
    """Offer clues for confirmation. No clue populates a confirmed answer."""
    result = {}
    for field, values in {
        "debit": {
            "no": r"not debited|no debit|nahi kate|नहीं कटे",
            "yes": r"debited|kat gaye|kate|कट गए|कटे",
        },
        "cash": {
            "partial": _PARTIAL,
            "none": r"no cash|no money|not dispense|nahi nikle|nahi diya|नहीं निकला|नहीं मिला",
        },
        "goal": {
            "escalate": r"escalat|unresolved|समाधान नहीं|resolve nahi",
            "compensation": r"compensat|मुआवजा|muawza",
            "timing": r"time limit|how long|time to|kitna time|समय सीमा|कितने दिन",
            "contact": r"contact number|संपर्क नंबर",
            "complaint": r"complaint|शिकायत",
        },
        "kyc": {
            "unchanged": r"no change|unchanged|कोई बदलाव नहीं|koi change nahi",
            "receipt": r"acknowledg|receipt|रसीद",
            "address": r"address|पता(?! चल| नहीं| है)",
        },
    }.items():
        for code, pattern in values.items():
            if re.search(pattern, text):
                result[field] = code
                break
    goal = atm_request(text)
    if goal and (
        not result.get("goal")
        or (goal == "compensation" and result["goal"] in {"timing", "complaint"})
    ):
        result["goal"] = goal
    return result


_CLUE_FIELDS = {
    "upi": {"debit"},
    "cards": {"debit"},
    "atm": {"debit", "cash", "goal"},
    "kyc": {"kyc"},
}


def valid_date(value: str) -> bool:
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return False
    return day.isoformat() == value and day <= SNAPSHOT


class IntakeTurn:
    """Lives for one request. Keep free text and transient answers out of the response."""

    def __init__(self, message: Complaint, lookup: Callable):
        self.message = message
        self.lookup = lookup
        self.text = normalize(message.text)
        self.f = message.facts
        self.facts = self.f.model_dump(exclude_none=True, exclude={"incident"})
        self.result = {
            "language": message.language,
            "training": True,
            "draft": None,
            "citation": None,
            "question": None,
            "signals": {},
            "confirmed": {},
            "follow_up": [],
            "team": "Specialist review",
        }

    def stop(self, reason: str, route: str = "refer") -> dict:
        return {**self.result, "route": route, "reason": reason}

    def ask(self, key: str, reason: str = "missing_fact") -> dict:
        return {**self.stop(reason, "clarify"), "question": question(key, self.message.language)}

    def urgent(self) -> dict:
        from ..desk.templates import URGENT

        follow = [
            key
            for key, pattern in {
                "upi": "upi|यूपीआई",
                "atm": "atm|एटीएम",
                "cards": "card|कार्ड",
                "kyc": "kyc|केवाईसी",
            }.items()
            if re.search(pattern, self.text) or self.f.product == key
        ]
        return {
            **self.stop("urgent_override" if self.message.urgent else "risk_signal", "urgent"),
            "team": "Fraud reporting",
            "safety": URGENT[self.message.language],
            "source": SAFETY_SOURCE,
            "follow_up": follow,
        }

    def route(self) -> dict:
        if self.message.urgent or self.f.authorised == "no":
            return self.urgent()
        if not self.text or len(self.text) > 500:
            return self.stop("invalid_input", "blocked")
        reason = screen(self.text)
        if reason == "urgent_review":
            return self.urgent()
        if reason == "sensitive_input":
            return self.stop("sensitive_input", "blocked")
        if unsafe_instruction(self.text):
            return self.stop("unsafe_instruction", "blocked")
        bounds = scope(self.text)
        if bounds is None:
            return self.stop("mixed_products")
        product = bounds["topic"] or self.f.product
        self.result["team"] = TEAMS.get(product, "Specialist review")
        if "unsure" in self.facts.values() or self.f.incident == "unsure":
            return self.stop("unconfirmed_fact")
        if self.f.product and self.f.product != product:
            return self.stop("conflicting_facts")
        if _RESTRICTED.search(self.text):
            return self.stop("account_or_institution_specific")
        if (
            reason == "insufficient_evidence"
            and not bounds["topic"]
            and not re.search(r"sent money|paise bheje|पैसे भेजे", self.text)
        ):
            return self.stop("unsupported_request")
        if not product:
            return self.ask("product")
        return self.review_facts(product, bounds["channel"], reason)

    def review_facts(self, product, channel, reason) -> dict:
        clues = {k: v for k, v in hints(self.text).items() if k in _CLUE_FIELDS[product]}
        if channel:
            clues["channel"] = channel
        self.result["signals"] = {"product": product, **clues}
        self.result["confirmed"] = self.facts
        duplicate = product == "cards" and bool(_DOUBLE.search(self.text))
        if self.conflict(product, clues, duplicate):
            return self.stop("conflicting_facts")
        if product == "atm" and (self.f.cash == "partial" or clues.get("cash") == "partial"):
            return self.stop("partial_cash")
        if duplicate:
            if not self.f.authorised:
                return self.ask("authorised")
            if not self.f.posted:
                return self.ask("posted")
            return self.stop("duplicate_charge")
        if reason == "outside_scope":
            return self.stop("unsupported_request")
        if product == "kyc":
            if not self.f.kyc:
                return self.ask("kyc")
            if self.f.kyc == "other":
                return self.stop("unsupported_kyc")
            return self.find(self.f.kyc)
        return self.payment(product, channel)

    def conflict(self, product, clues, duplicate) -> bool:
        permitted = {"product"}
        if product == "kyc":
            permitted.add("kyc")
        else:
            permitted.update(("authorised", "debit", "domestic"))
            if product == "atm":
                permitted.update(("goal", "cash"))
            elif duplicate:
                permitted.add("posted")
            else:
                permitted.update(("channel", "outcome"))
        if set(self.facts) - permitted or (product == "kyc" and self.f.incident is not None):
            return True
        if self.f.channel and not self.f.channel.startswith(
            "upi-" if product == "upi" else "card-"
        ):
            return True
        for key, value in clues.items():
            # General mentions of a complaint may coexist with a more precise goal.
            if key == "goal" and value not in {"timing", "compensation"}:
                continue
            if key in self.facts and self.facts[key] != value:
                return True
        return False

    def payment(self, product, channel) -> dict:
        f = self.f
        if product == "upi" and not channel and not f.channel:
            return self.ask("channel_upi")
        if not f.authorised:
            return self.ask("authorised")
        if product == "atm":
            if not f.cash:
                return self.ask("cash")
            if f.cash != "none":
                return self.stop("cash_dispensed")
            if not f.goal:
                return self.ask("goal")
            intent = f.goal
        else:
            if not f.channel:
                return self.ask("channel_" + product)
            if _PENDING.search(self.text) or f.outcome == "pending":
                return self.stop("pending_payment")
            person = f.channel in ("upi-person", "card-transfer")
            if not f.outcome:
                return self.ask("outcome_person" if person else "outcome_merchant")
            if f.outcome == "complete":
                return self.stop("completed_payment")
            if f.outcome != ("no-credit" if person else "no-confirmation"):
                return self.stop("conflicting_facts")
            intent = f.channel
        if not f.debit:
            return self.ask("debit")
        if f.debit != "yes":
            return self.stop("no_confirmed_debit")
        if not f.domestic:
            return self.ask("domestic")
        if f.domestic != "yes":
            return self.stop("outside_domestic_scope")
        if not f.incident:
            return self.ask("incident")
        if not valid_date(f.incident):
            return self.ask("incident", "invalid_incident")
        self.result["confirmed"]["incident"] = f.incident
        return self.find(intent)

    def find(self, intent: str) -> dict:
        try:
            hit = self.lookup(intent, checked_only=self.message.checked_only)
        except Exception:
            # Contain runtime errors at the optional search dependency boundary.
            # No exception strings, document contents or submitted text in responses.
            return self.stop("search_unavailable")
        if not hit:
            return self.stop("evidence_unavailable")
        try:
            evidence = present(
                hit, intent, self.message.language, checked_only=self.message.checked_only
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.stop("citation_mismatch")
        return {
            **self.stop("policy_review_required", "evidence_review"),
            **evidence,
            "intent": intent,
        }


def assess(message: Complaint, lookup: Callable = locate) -> dict:
    """Recompute every turn. Only a controlled intent can enter research lookup."""
    return IntakeTurn(message, lookup).route()
