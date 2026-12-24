"""Small multilingual search vocabulary. These terms are clues, never confirmed facts."""

import re

from ..passages import Passage
from .retrieval import normalize

# Each entry links everyday wording to a concept in the official document.
# Only accepted terms are appended to the lexical query. E5 sees the original.
_TERMS = {
    "timing": "time limit recredit calendar days",
    "compensation": "compensation delay",
    "contact": "contact numbers helpline",
    "complaint": "lodge complaint failed transaction",
    "escalation": "complaint dissatisfied reply ombudsman",
    "dispense": "cash not dispensed withdrawal",
    "receipt": "acknowledgement submitting documents",
    "update": "individual periodic updation declaration",
    "safety": "fraud caution",
    "online": "card not present commerce",
    "terminal": "point sale charge slip",
    "transfer": "beneficiary transfer credit",
    "merchant": "merchant transaction confirmation",
}
# Ordering matters for nested requests, e.g. an escalation mentions a complaint.
_ATM = (
    (
        "escalation",
        r"escalat|reject|unresolved|dissatisf|not satisf|satisf\w* nahi|resolve nahi|खारिज|असंतुष्ट|संतुष्ट नहीं|समाधान नहीं|आगे किस",
    ),
    ("contact", r"helpline|help.?desk|phone|contact|toll.?free|संपर्क|फोन|नंबर"),
    (
        "compensation",
        r"compensa|penalt|extra|late fee|claim|\bowes?\b|bharpa[iy]|mu[aā]w|harjana|भरपाई|मुआव|जुर्माना|अतिरिक्त|क्षतिपूर्ति",
    ),
    (
        "timing",
        r"\bwhen\b|how (?:soon|long|many days)|time (?:frame|limit|to)|turnaround|deadline|window|kitn[ae] (?:din|time)|\bkab\b|कब|समय|अवधि|कितने दिन|अंतिम तारीख",
    ),
    ("complaint", r"complai|grievance|report|shikayat|शिकायत|कहाँ बता"),
    ("dispense", r"cash|notes?\b|dispens|withdraw|empty|nikl|nikal|नकद|निकाल|नोट|निकले"),
)
_KYC = (
    ("safety", r"caution|precaution|suspicious|link|scam|fraud|लिंक|संदिग्ध"),
    (
        "receipt",
        r"acknow|receipt|reciept|were received|proof|acceptance|confirmation|informed|notify|told|pavati|pata kaise|batayega|प्रमाण|पावती|रसीद|पुष्टि|सूचित|पता चले",
    ),
    (
        "update",
        r"updat|address|declar|unchanged|renew|residen|change|periodic|move|same|ghar|badal|badla|bina|shift|पता|घर|बदल|आवधिक|नवीनीकरण|घोषणा|समान|वही|अद्यतन",
    ),
)
_CARD = (
    ("online", r"online|web.?site|e.?commerce|portal|\bapp\b|cnp\b|ऑनलाइन|वेबसाइट|पोर्टल|ऐप"),
    (
        "transfer",
        r"transfer|remit|beneficiary|second card|another card|card to card|receiving card|doosr|dusre|भेजने वाले|गंतव्य|दूसरे|कार्ड से कार्ड|ट्रांसफर|प्राप्तकर्ता",
    ),
    (
        "terminal",
        r"swip|\btap|reader|physical|terminal|\bpos\b|counter|kiosk|insert|till\b|cashier|machine|मशीन|टैप|स्वाइप|काउंटर|पर्ची|पीओएस",
    ),
)
_UPI = (
    ("merchant", r"merchant|vendor|shop|duka{1,2}n|store|\bqr\b|cashier|व्यापारी|दुकान|क्यूआर"),
    (
        "transfer",
        r"transfer|beneficiary|recipient|friend|sister|brother|bhai|behen|dost|person|भाई|बहन|दोस्त|ट्रांसफर|प्राप्तकर्ता",
    ),
)
_RULES = {
    key: tuple((name, re.compile(pattern)) for name, pattern in rules)
    for key, rules in (("atm", _ATM), ("kyc", _KYC), ("cards", _CARD), ("upi", _UPI))
}


def matches(text: str, topic: str | None) -> tuple[str, ...]:
    """All channel and intent signals in normalised text, before resolving conflicts."""
    return tuple(name for name, pattern in _RULES.get(topic, ()) if pattern.search(text))


def concepts(query: str, topic: str | None) -> tuple[str, ...]:
    """Emit one lead concept, except when two payment channels conflict."""
    text = normalize(query)
    found = matches(text, topic)
    # "When" can describe the incident rather than request a deadline.
    if (
        topic == "atm"
        and found[:2] == ("timing", "complaint")
        and re.search(r"\b(?:complaint|grievance) when\b", text)
    ):
        return ("complaint",)
    if topic in ("cards", "upi") and len(found) > 1:
        return ()
    return found[:1]


def expand(query: str, clues: tuple[str, ...]) -> str:
    return " ".join([normalize(query), *(_TERMS[key] for key in clues)])


def facets(passage: Passage) -> frozenset[str]:
    """Read evidence fields, never question IDs, expected labels or document locators."""
    heading = normalize(passage.section.heading)
    body = normalize(passage.section.text)
    # For FAQ documents, the question identifies the purpose more precisely
    # than boilerplate about remedies shared by the full answers.
    if "atm" in passage.section.topics:
        if "time limit" in heading:
            return frozenset({"timing"})
        if "contact number" in heading:
            return frozenset({"contact"})
        if "not satisfied" in body or "ombudsman" in body:
            return frozenset({"escalation"})
        if "compensat" in heading:
            return frozenset({"compensation"})
        if "lodge a complaint" in body:
            return frozenset({"complaint"})
        if "cash not dispensed" in body:
            return frozenset({"dispense"})
    if "kyc" in passage.section.topics:
        if "fraud" in heading:
            return frozenset({"safety"})
        if "acknowledg" in heading:
            return frozenset({"receipt"})
        if "periodic" in heading:
            return frozenset({"update"})
    if not {"cards", "upi"}.intersection(passage.section.topics):
        return frozenset()
    if "card not present" in body:
        return frozenset({"online"})
    if "point of sale" in body:
        return frozenset({"terminal"})
    if "transfer" in body and "beneficiary" in body:
        return frozenset({"transfer"})
    if "merchant" in body and "confirmation" in body:
        return frozenset({"merchant"})
    return frozenset()
