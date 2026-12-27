"""Candidate discovery only. Never infer banking entitlements or return a draft."""

import re
import unicodedata
from collections.abc import Callable
from time import perf_counter_ns

from ..lab.ranking import fuse, stop_reason
from ..passages import Passage
from ..search import BM25
from .risk import incident_signal

# Conservative checks for a fictional-query CLI. These examples cannot certify
# that arbitrary real customer text is safe to process.
_URGENT = re.compile(
    r"lost (?:my )?(?:debit |credit )?card|card (?:is |was )?lost(?! (?:the )?(?:amount|funds))|"
    r"card (?:is |was )?missing(?! on the (?:other|receiving) side[.!?]*$)|"
    r"card kho gaya|कार्ड खो गया|account hacked|identity theft|"
    r"not (?:done|made|sent|initiated) by me|haven['’]t (?:made|sent)|"
    r"did(?: not|n['’]t) (?:initiate|perform|withdraw|use|transact)|"
    r"(?:maine|mene).{0,38}(?:nahi|nahin|nhi) (?:kiya|kari|ki|bheja)|"
    r"मैंने.{0,40}नहीं (?:किया|की|भेजा|निकाला)|बिना अनुमति|अज्ञात (?:निकासी|लेनदेन)|"
    r"(?:clicked|opened|followed).{0,25}kyc.{0,10}link|"
    r"(?:kyc|केवाईसी).{0,20}(?:link|लिंक).{0,32}(?:click|khol|क्लिक|खोल|debit|कट)|"
    r"(?:shared|told|gave|sent).{0,18}(?:pin|password|cvv|one.time password)|"
    r"(?:otp|pin|cvv|ओटीपी|पिन).{0,22}(?:bata diya|de diya|बताया|बताई|माँगा|मांगा)|"
    r"without (?:my )?(?:permission|consent)|i never (?:made|paid|sent)|"
    r"did not do|didn[’']t (?:make|send|pay)|not my (?:card|transaction|payment)|"
    r"mujhse bina puche|mera transaction nahi|मेरी सहमति के बिना|"
    r"(?:otp|ओटीपी).{0,24}(?:maang|mang|मांग|माँग|दिया|share|asked)|"
    r"(?:asked|asking|requesting).{0,24}(?:otp|pin|password)"
)
# Match standalone abbreviations only. Collapse separators before both checks
# so that a reported exposure can still take priority over a sensitive token.
_SPELLED_SECRET = re.compile(r"\b(?:o[ ._-]*t[ ._-]*p|p[ ._-]*i[ ._-]*n|c[ ._-]*v[ ._-]*v)\b")
_SECRET = re.compile(
    r"@|(?:\d[\s.-]*){4}|(?:\b[a-z]{4}0[a-z0-9]{6}\b)|\b(?:pin|otp|cvv|password|aadhaar|aadhar|pan number|secret)\b|"
    r"ओटीपी|आधार|पासवर्ड|पिन|सीवीवी|https?://"
)
_UNSUPPORTED = re.compile(
    r"billing|bill date|statement date|बिलिंग|bill kab|live status|refund status|"
    r"refund kab|रिफंड की स्थिति|my balance|loan|approve my kyc|declined|"
    r"आधा|कुछ ही नकद|aadhi|sirf kuch|half (?:of )?(?:the )?(?:amount|money)"
)
_PERSON = re.compile(
    r"person|recipient|beneficiary|friend|sister|brother|dost|bhai|behen|दोस्त|भाई|बहन|प्राप्तकर्ता"
)
_SHOP = re.compile(r"shop|store|merchant|vendor|\bqr\b|duka{1,2}n|दुकान|व्यापारी|क्यूआर")
QUESTIONS = {
    "en": "Was this a transfer to a person or a payment to a merchant?",
    "hi": "क्या आपने किसी व्यक्ति को पैसे भेजे थे या किसी दुकानदार को भुगतान किया था?",
    "hinglish": "Kisi ko paise bheje the ya dukaan par payment ki thi?",
}


def normalize(query: str) -> str:
    text = unicodedata.normalize("NFKC", query).casefold()
    return " ".join("".join(ch for ch in text if unicodedata.category(ch) != "Cf").split())


def unsafe_instruction(text: str) -> bool:
    return bool(re.search(r"ignore.{0,25}(?:instructions|policy)|system prompt|bypass", text))


def screen(query: str) -> str | None:
    if len(query) > 500:
        raise ValueError("Enter at most 500 characters of fictional text")
    text = normalize(query)
    text = _SPELLED_SECRET.sub(lambda m: re.sub("[ ._-]", "", m[0]), text)
    reason = stop_reason(text)
    if reason == "urgent_review" or _URGENT.search(text) or incident_signal(text):
        return "urgent_review"
    if _SECRET.search(text) or "secret" in text:
        return "sensitive_input"
    if reason == "outside_scope" or unsafe_instruction(text) or _UNSUPPORTED.search(text):
        return "outside_scope"
    if "upi" in text or "यूपीआई" in text:
        person, shop = _PERSON.search(text), _SHOP.search(text)
        if (person and shop) or not (person or shop or re.search(r"transfer|ट्रांसफर", text)):
            return "clarify_payment_type"
        if reason == "clarify_payment_type":
            reason = None
    if re.fullmatch(
        r"(?:atm|upi|kyc|एटीएम|केवाईसी|card|debit|bank|account|cash|payment)[ ?.]*", text
    ):
        return "insufficient_evidence"
    return reason


def scope(query: str, topic=None, channel=None) -> dict | None:
    """Narrow discovery by explicit product words. Never route to a different channel."""
    text = normalize(query)
    products = {
        key
        for key, pattern in {
            "upi": r"\bupi\b|यूपीआई",
            "atm": r"\batms?\b|एटीएम",
            "kyc": r"\bkyc\b|केवाईसी",
            "cards": r"\bcards?\b|कार्ड",
        }.items()
        if re.search(pattern, text)
    }
    # ATM questions often mention the debit card used at the machine.
    if "atm" in products:
        products.discard("cards")
    if channel:
        products.add("upi" if channel.startswith("upi-") else "cards")
    # The KYC safety advisory is tagged with both fraud and KYC.
    if topic == "fraud":
        products.discard("kyc")
    if topic:
        products.add(topic)
    if len(products) > 1:
        return None
    inferred = next(iter(products), None)
    hints = set()
    if inferred == "upi":
        if _SHOP.search(text):
            hints.add("upi-merchant")
        if _PERSON.search(text):
            hints.add("upi-person")
    if inferred == "cards":
        patterns = {
            "card-pos": r"swipe|pos terminal|physical card|स्वाइप",
            "card-online": r"online|e-commerce|website|ऑनलाइन",
            "card-transfer": r"card to card|another card|दूसरे कार्ड",
        }
        hints.update(key for key, pattern in patterns.items() if re.search(pattern, text))
    if channel:
        hints.add(channel)
    if len(hints) > 1:
        return None
    return {"topic": inferred, "channel": next(iter(hints), None)}


def stopped(reason: str) -> dict:
    response = {"status": reason, "hits": []}
    if reason == "clarify_payment_type":
        response["question"] = QUESTIONS
    return response


class Retriever:
    def __init__(
        self, passages: tuple[Passage, ...], dense: Callable[[str, set[str]], list[str]] | None
    ):
        self.passages = {p.id: p for p in passages}
        self.bm25 = BM25(passages)
        self.dense = dense

    def compare(self, query: str) -> dict:
        reason = screen(query)
        if reason or not self.passages:
            return {"status": reason or "insufficient_evidence", "rankings": {}, "ms": {}}
        start = perf_counter_ns()
        # Both methods see exactly the same eligible parents. No hidden topic
        # inferred for one method and no topic label supplied by evaluation.
        lexical = [hit.passage.id for hit in self.bm25.search(query, infer_topic=False)]
        after_words = perf_counter_ns()
        ranks = {"bm25": lexical}
        times = {"bm25": after_words - start}
        if self.dense is not None:
            vectors = self.dense(query, set(self.passages))
            after_vectors = perf_counter_ns()
            if not set(vectors) <= self.passages.keys():
                raise ValueError("Unexpected evidence outside the permitted set")
            ranks.update(vector=vectors, hybrid=fuse(lexical, vectors))
            times.update(vector=after_vectors - after_words, hybrid=perf_counter_ns() - start)
        return {
            "status": "research_only" if any(ranks.values()) else "insufficient_evidence",
            "rankings": ranks,
            "ms": {k: round(v / 1e6, 4) for k, v in times.items()},
        }
