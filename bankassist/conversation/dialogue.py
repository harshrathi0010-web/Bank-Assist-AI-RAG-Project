"""Slot filling and localized confirmations. No raw utterance enters session state."""

import re
from dataclasses import dataclass, field

from ..desk.templates import URGENT
from ..policy.questions import LABELS, LANGUAGES, OPTIONS, PROMPTS
from .guardrails import incident, inspect
from .intent import extract, polarity, product

QUESTIONS = {
    **PROMPTS,
    "authorised": (
        "Did you initiate or approve this transaction yourself?",
        "क्या आपने खुद यह लेनदेन किया या इसकी अनुमति दी थी?",
        "Kya ye transaction aapne khud kiya ya approve kiya tha?",
    ),
    "card_issue": (
        "What happened with the card?",
        "कार्ड में क्या समस्या हुई?",
        "Card mein kya problem hui?",
    ),
    "confirm": ("Are these details correct?", "क्या ये जानकारी सही है?", "Kya ye details sahi hain?"),
    "incident": (
        "When did it happen? Use the training calendar below.",
        "यह कब हुआ? अभ्यास की तारीख चुनें।",
        "Ye kab hua? Training calendar se date chunein.",
    ),
}
ATM_PERMISSION = (
    "Did you try to withdraw the money yourself? Choose Yes even if the ATM gave you no cash.",
    "क्या आपने खुद पैसे निकालने की कोशिश की थी? अगर आपने कोशिश की थी और नकद नहीं मिला, तो भी हाँ चुनें।",
    "Kya aapne khud ATM se paise nikalne ki koshish ki thi? Agar haan, cash na milne par bhi Haan chunein.",
)
PERMISSION = {
    "yes": ("Yes, I did", "हाँ, मैंने किया", "Haan, maine kiya"),
    "no": ("No, it wasn't me", "नहीं, मैंने नहीं किया", "Nahi, maine nahi kiya"),
}
BUTTONS = {
    **OPTIONS,
    "card_issue": ("card", "duplicate", "billing", "other"),
    "confirm": ("confirm", "restart"),
    "incident": ("today", "yesterday", "unsure"),
}
WORDS = {
    **LABELS,
    "today": ("Today · 21 Dec", "आज · 21 दिसम्बर", "Aaj · 21 Dec"),
    "yesterday": ("Yesterday · 20 Dec", "कल · 20 दिसम्बर", "Kal · 20 Dec"),
    "card": ("Declined purchase", "भुगतान अस्वीकृत", "Payment decline"),
    "duplicate": ("Charged twice", "दो बार कटे", "Do baar charge"),
    "billing": ("Statement or bill", "स्टेटमेंट या बिल", "Statement ya bill"),
    "confirm": ("Yes, check guidance", "हाँ, जानकारी दिखाएँ", "Haan, guidance dikhayein"),
    "restart": ("Correct details", "जानकारी बदलें", "Details badlein"),
}
FIELDS = {
    "product": ("Service", "सेवा", "Service"),
    "cash": ("Cash received", "मिली रकम", "Cash mila"),
    "debit": ("Account debited", "राशि कटी", "Paise kate"),
    "incident": ("Date", "तारीख", "Date"),
    "domestic": ("In India", "भारत में", "India mein"),
    "authorised": ("Authorised", "आपकी अनुमति", "Aapki permission"),
    "channel_upi": ("Paid to", "भुगतान किसे किया", "Kisko bheja"),
    "outcome_person": ("Recipient", "प्राप्तकर्ता", "Recipient"),
    "outcome_merchant": ("Merchant", "व्यापारी", "Merchant"),
    "card_issue": ("Issue", "समस्या", "Problem"),
    "kyc": ("Request", "अनुरोध", "Request"),
}
REFER = (
    "I don't have verified training guidance for this situation. You can request a review below.",
    "इस स्थिति के लिए सत्यापित अभ्यास जानकारी उपलब्ध नहीं है। आप समीक्षा का अनुरोध कर सकते हैं।",
    "Is case ke liye verified training guidance nahi hai. Aap review ki request kar sakte hain.",
)
BLOCK = (
    "Please remove private information, codes or instructions and try again.",
    "निजी जानकारी, कोड या निर्देश हटाकर फिर से कोशिश करें।",
    "Private details, codes ya instructions hata kar dobara try karein.",
)


@dataclass
class Dialogue:
    language: str
    facts: dict = field(default_factory=dict)
    issue: str = "other"
    waiting: str = "product"
    confirmed: bool = False

    def say(self, phrases):
        return phrases[LANGUAGES.index(self.language)]

    def summary(self):
        return [
            {
                "label": self.say(names),
                "value": self.facts[k] if k == "incident" else self.say(WORDS[self.facts[k]]),
            }
            for k, names in FIELDS.items()
            if k in self.facts
        ]

    def ask(self, key):
        self.waiting = key
        choices = BUTTONS[key]
        if key not in ("incident", "confirm"):
            choices = (*choices, "unsure")
        prompt = ATM_PERMISSION if key == "authorised" and self.issue == "atm" else QUESTIONS[key]
        labels = WORDS | PERMISSION if key == "authorised" else WORDS
        return {
            "route": "confirm" if key == "confirm" else "clarify",
            "field": key,
            "message": self.say(prompt),
            "choices": [{"value": v, "label": self.say(labels[v])} for v in choices],
        }

    def reset(self):
        self.facts.clear()
        self.confirmed = False
        self.issue = "other"
        return self.ask("product")

    def urgent(self):
        self.issue = "fraud"
        self.waiting = ""
        self.facts.clear()
        self.confirmed = False
        return {"route": "urgent", "message": URGENT[self.language]}

    def refer(self):
        self.waiting = ""
        return {"route": "refer", "message": self.say(REFER)}

    def next_step(self):
        f = self.facts
        group = f.get("product")
        if f.get("authorised") == "no":
            return self.urgent()
        if not group:
            return self.ask("product")
        if group == "atm":
            if "cash" not in f:
                return self.ask("cash")
            self.issue = {"partial": "partial", "none": "atm"}.get(f["cash"], "other")
        elif group == "upi":
            if "pending" in f:
                self.issue = "pending"
                return self.refer()
            if "channel_upi" not in f:
                return self.ask("channel_upi")
            kind = f["channel_upi"].split("-")[1]
            field = "outcome_" + kind
            # A person and a shop use different evidence and questions.
            f.pop("outcome_merchant" if kind == "person" else "outcome_person", None)
            if field not in f:
                return self.ask(field)
            self.issue = (
                kind
                if f[field] in ("no-confirmation", "no-credit")
                else "pending"
                if f[field] == "pending"
                else "other"
            )
        elif group == "cards":
            if "card_issue" not in f:
                return self.ask("card_issue")
            self.issue = f["card_issue"]
        else:
            if "kyc" not in f:
                return self.ask("kyc")
            self.issue = {"receipt": "receipt", "address": "kyc"}.get(f["kyc"], "other")
        if self.issue not in {"atm", "person", "merchant", "card", "kyc"}:
            return self.refer()
        if group != "kyc":
            for key in ("incident", "authorised", "debit", "domestic"):
                if key not in f:
                    return self.ask(key)
            if f["domestic"] != "yes" or f["debit"] != ("no" if group == "cards" else "yes"):
                return self.refer()
        return self.ask("confirm")

    def advance(self, raw=None, choice=None):
        if raw is not None:
            result, value = inspect(raw)
            if result == "urgent":
                return self.urgent()
            if result == "blocked":
                return {"route": "blocked", "message": self.say(BLOCK)}
        else:
            value = ""
        if self.issue == "fraud":
            return self.urgent()
        answer = choice or polarity(value)
        if self.waiting == "authorised" and answer == "no":
            return self.urgent()
        if choice == "restart" or (self.waiting == "confirm" and answer == "no"):
            return self.reset()
        if self.waiting == "confirm" and answer in {"confirm", "yes"}:
            self.confirmed = True
            self.waiting = ""
            return {"route": "ready"}
        group = product(value) if value else None
        previous = self.facts.get("product")
        if self.confirmed or not self.waiting:
            # Leave the handoff available when asked for more help.
            # A new problem needs a new session and fresh facts.
            return self.refer()
        if group == "mixed" or (group and previous and group != previous):
            return self.reset()
        if answer == "unsure":
            return self.refer()
        if choice:
            if self.waiting == "incident":
                self.facts["incident"] = incident(choice)
            else:
                self.facts[self.waiting] = choice
        else:
            if group:
                self.facts["product"] = group
            if re.search(
                r"\b(?:my |current |check |show )balance\b|^balance\b|refund status|live status|loan|approve my kyc|"
                r"compensation|refund kab|how long|when.{0,40}refund|कितने दिन|कब वापस|कितने पैसे हैं|"
                r"मुआवजा|ऋण|रिफंड की स्थिति",
                value,
            ):
                return self.refer()
            if (
                self.waiting == "authorised"
                and answer is None
                and re.match(r"^(?:no|nahi|nhi|नहीं)[, .]", value)
            ):
                # "No, there was no cash" may be about the result. Ask again
                # unless the safety screen already identified a denial.
                if not re.search(r"cash|paise|money|नकद|पैसे", value):
                    return self.urgent()
                return self.ask("authorised")
            if self.waiting in ("debit", "domestic", "authorised") and answer in ("yes", "no"):
                self.facts[self.waiting] = answer
            if group or previous:
                self.facts.update(extract(value, group or previous))
        return self.next_step()
