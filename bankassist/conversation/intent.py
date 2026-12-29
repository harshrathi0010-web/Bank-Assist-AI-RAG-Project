"""Conservative fact extraction. The customer must confirm inferred facts before search."""

import re

from ..policy.complaints import hints
from ..policy.retrieval import scope
from .guardrails import incident

YES = {
    "yes",
    "y",
    "yes i did",
    "i did",
    "i did it",
    "haan",
    "han",
    "ha",
    "ji",
    "ji haan",
    "हाँ",
    "हां",
    "जी",
    "सही है",
    "correct",
    "confirm",
}
NO = {"no", "n", "nope", "nahi", "nahin", "nhi", "no i didn't", "नहीं", "नही"}
UNKNOWN = {"unknown", "unsure", "not sure", "i don't know", "pata nahi", "पता नहीं"}


def polarity(text):
    value = text.strip(" .?!।")
    if value in YES:
        return "yes"
    if value in NO:
        return "no"
    if value in UNKNOWN:
        return "unsure"
    return None


def normalize_terms(text):
    """Limited alias normalization, with word boundaries for acronyms."""
    text = re.sub(r"\bk[. ]*y[. ]*c\b|के\s*वाई\s*सी", "kyc", text)
    text = re.sub(r"\bu[. ]*p[. ]*i\b", "upi", text)
    return re.sub(r"\ba[. ]*t[. ]*m\b|\bcash machine\b", "atm", text)


def product(text):
    bounds = scope(normalize_terms(text))
    if bounds is None:
        return "mixed"
    return bounds["topic"]


_PERSON = re.compile(
    r"\b(?:receiver|mother|father|mum|dad|mummy|papa|family|cousin|uncle|aunt)\b|माँ|मां |पापा|व्यक्ति|पिता"
)
_SELLER = re.compile(r"\b(?:seller|retailer|counter|checkout)\b|विक्रेता|स्टोर")
_NO_CREDIT = re.compile(
    r"not (?:been )?(?:credited|received)|never (?:got|received|arrived)|"
    r"did(?: not|n.t) (?:get|receive|reach|arrive)|has(?: not|n.t) (?:arrived|reached)|"
    r"(?:got|received) nothing|no credit|(?:nahi|nhi|nahin) (?:mil|aay|pahu|hua)|"
    r"नहीं (?:मिल|आए|आया|पहुंच|पहुँच|हुआ|हुई)"
)
_NO_CONFIRMATION = re.compile(
    r"no (?:upi )?(?:payment )?confirmation|confirm(?:ation)? (?:nahi|nhi|missing)|"
    r"(?:पुष्टि|सूचना) नहीं|संदेश.{0,16}नहीं आया|did(?: not|n.t) (?:get|receive) confirmation"
)


def payment_fields(text):
    bounds = scope("upi " + text)
    values = {}
    if not bounds:
        return values
    person = bounds["channel"] == "upi-person" or _PERSON.search(text)
    merchant = bounds["channel"] == "upi-merchant" or _SELLER.search(text)
    if person and merchant:
        return values
    if person or merchant:
        values["channel_upi"] = "upi-person" if person else "upi-merchant"
    if re.search(r"pending|processing|stuck|atka|लंबित|अटका", text):
        values["pending"] = "yes"
    elif _NO_CONFIRMATION.search(text):
        values["outcome_merchant"] = "no-confirmation"
    elif _NO_CREDIT.search(text):
        values["outcome_person"] = "no-credit"
    return values


def extract(text, group):
    """Extract only known fact codes. Unknown slots stay empty."""
    values = {}
    clues = hints(text)
    if group == "kyc":
        if "kyc" in clues:
            values["kyc"] = clues["kyc"]
        elif re.search(r"\bad{1,2}res{1,2}\b|pata badal|पता बदल", text):
            values["kyc"] = "address"
        return values
    day = incident(text)
    if day:
        values["incident"] = day
    if re.search(r"international|outside india|not (?:in india|domestic)|abroad|विदेश", text):
        values["domestic"] = "no"
    elif re.search(r"\bin india\b|\bdomestic\b|भारत में|india mein", text):
        values["domestic"] = "yes"
    if re.search(r"\bi (?:authori[sz]ed|approved)|maine kiya|मैंने किया", text):
        values["authorised"] = "yes"
    if re.search(
        r"not (?:been )?(?:debited|charged|deducted)|no debit\b|no (?:money|amount) (?:was )?deducted|"
        r"(?:nahi|nhi) (?:kat[ae]|hua debit)|debit (?:nahi|nhi) hua|नहीं कट",
        text,
    ):
        values["debit"] = "no"
    elif re.search(
        r"debited|deducted|money (?:went out|taken)|kat (?:gaye|gae|gya)|paise kate|कट (?:गए|गये)|कटे",
        text,
    ):
        values["debit"] = "yes"
    if group == "atm":
        if clues.get("cash") == "partial" or re.search(
            r"some cash|kam paise|कुछ ही|पूरे पैसे नहीं|आधे पैसे|aadh[ae] paise|partial cash", text
        ):
            values["cash"] = "partial"
        elif clues.get("cash") == "none" or re.search(
            r"did(?: not|n.t) (?:get|give|receive|dispense) (?:any |the |my )?(?:cash|money|notes)|"
            r"cash (?:nahi|nhi)|without (?:dispensing |giving me )?(?:any )?(?:cash|money)|"
            r"gave nothing|dispensed nothing|no notes|zero cash|नहीं निकल|नकदी? नहीं|"
            r"(?:पैसे|रुपया|नोट) नहीं दि[यए]|"
            r"(?:paise|note|kuch) (?:nahi|nhi) (?:nikl|aay|mil)|mila kuch nahi",
            text,
        ):
            values["cash"] = "none"
        elif re.search(r"(?:रकम|राशि) नहीं मिली", text) and not re.search(
            r"रिफंड|वापस|जमा|वापसी|refund|credited|reversal", text
        ):
            values["cash"] = "none"
        elif re.search(r"full (?:cash|amount)|पूरी राशि|poora cash", text):
            values["cash"] = "full"
    if group == "upi":
        values.update(payment_fields(text))
    if group == "cards":
        declined = re.search(r"declin|reject|refused|अस्वीकार|अस्वीकृत|रिजेक्ट|डिक्लाइन|ठुकरा|नामंजूर", text)
        repeated = re.search(r"twice|duplicate|do baar|दो बार", text)
        if repeated and (not declined or values.get("debit") != "no"):
            values["card_issue"] = "duplicate"
        elif re.search(r"statement|bill|बिल|स्टेटमेंट", text):
            values["card_issue"] = "billing"
        elif declined:
            values["card_issue"] = "card"
    return values
