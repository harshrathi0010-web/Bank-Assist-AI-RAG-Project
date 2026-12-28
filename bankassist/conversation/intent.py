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


def product(text):
    bounds = scope(text)
    if bounds is None:
        return "mixed"
    return bounds["topic"]


def extract(text, group):
    """Extract only known fact codes. Unknown slots stay empty."""
    values = {}
    clues = hints(text)
    if group == "kyc":
        if "kyc" in clues:
            values["kyc"] = clues["kyc"]
        elif re.search(r"address|pata badal|पता बदल", text):
            values["kyc"] = "address"
        return values
    day = incident(text)
    if day:
        values["incident"] = day
    if re.search(r"international|outside india|abroad|विदेश", text):
        values["domestic"] = "no"
    elif re.search(r"\bin india\b|\bdomestic\b|भारत में|india mein", text):
        values["domestic"] = "yes"
    if re.search(r"\bi (?:authori[sz]ed|approved)|maine kiya|मैंने किया", text):
        values["authorised"] = "yes"
    if re.search(r"not (?:been )?(?:debited|charged|deducted)|no debit|nahi kate|नहीं कटे", text):
        values["debit"] = "no"
    elif re.search(
        r"debited|deducted|money (?:went out|taken)|kat (?:gaye|gae|gya)|paise kate|कट (?:गए|गये)|कटे",
        text,
    ):
        values["debit"] = "yes"
    if group == "atm":
        if clues.get("cash") == "partial" or re.search(
            r"some cash|kam paise|कुछ ही|पूरे पैसे नहीं", text
        ):
            values["cash"] = "partial"
        elif clues.get("cash") == "none" or re.search(
            r"did(?: not|n.t) (?:get|give|receive|dispense) (?:any |the |my )?(?:cash|money|notes)|"
            r"cash (?:nahi|nhi)|without (?:any )?cash|gave nothing|dispensed nothing|no notes|नहीं निकले|नकद नहीं",
            text,
        ):
            values["cash"] = "none"
        elif re.search(r"full (?:cash|amount)|पूरी राशि|poora cash", text):
            values["cash"] = "full"
    if group == "upi":
        bounds = scope("upi " + text)
        if bounds and bounds.get("channel"):
            values["channel_upi"] = bounds["channel"]
        if re.search(r"pending|processing|stuck|atka|लंबित|अटका", text):
            values["pending"] = "yes"
        elif re.search(
            r"no confirmation|confirmation nahi|पुष्टि नहीं|did not get confirmation|didn.t receive confirmation",
            text,
        ):
            values["outcome_merchant"] = "no-confirmation"
        elif re.search(
            r"not (?:credited|received)|never (?:got|received)|did(?: not|n.t) (?:get|receive)|no credit|nahi mil|nahi aay|नहीं मिल|नहीं पहुंचे",
            text,
        ):
            values["outcome_person"] = "no-credit"
    if group == "cards":
        if re.search(r"twice|duplicate|do baar|दो बार", text):
            values["card_issue"] = "duplicate"
        elif re.search(r"statement|bill|बिल|स्टेटमेंट", text):
            values["card_issue"] = "billing"
        elif re.search(r"declin|reject|अस्वीकार|रिजेक्ट|डिक्लाइन", text):
            values["card_issue"] = "card"
    return values
