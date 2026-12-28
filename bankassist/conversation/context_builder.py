"""Fictional customer release v1. Never expose internal handbook notes or candidate PDFs."""

from dataclasses import dataclass

from ..lab.fixtures import BY_ID
from ..policy.questions import LANGUAGES

EDITION = "customer-demo-v1"


@dataclass(frozen=True)
class Article:
    issue: str
    title: str
    steps: tuple[str, str, str]


GUIDE = {
    "ATM-01": Article(
        "atm",
        "ATM withdrawal without cash",
        (
            "Ask ATM support to check the withdrawal against the cash dispensed. If you need a review, raise a complaint here and keep its reference in My Complaints.",
            "एटीएम सहायता टीम से निकासी और दी गई नकदी की जाँच करने को कहें। समीक्षा के लिए यहाँ शिकायत दर्ज करें और मेरी शिकायतें में उसका संदर्भ देखें।",
            "ATM support se withdrawal aur machine se nikle cash ka record check karne ko kahein. Review ke liye yahan complaint raise karein. Reference My Complaints mein milega.",
        ),
    ),
    "UPI-01": Article(
        "person",
        "UPI transfer to a person",
        (
            "Ask the transfers team to check why the recipient has no credit for the debited UPI transfer. You can open a transfer complaint here.",
            "यूपीआई ट्रांसफर में राशि कटने के बाद भी प्राप्तकर्ता को पैसे नहीं मिले। ट्रांसफर टीम से जाँच के लिए यहाँ शिकायत दर्ज कर सकते हैं।",
            "UPI se paise kate, par recipient ko nahi mile. Transfer team se payment check karane ke liye yahan complaint raise kar sakte hain.",
        ),
    ),
    "UPI-02": Article(
        "merchant",
        "Missing merchant confirmation",
        (
            "Ask merchant payments support to check the missing UPI confirmation. You can open a merchant payment complaint here.",
            "यूपीआई भुगतान की पुष्टि दुकानदार को नहीं मिली। मर्चेंट पेमेंट टीम से जाँच के लिए यहाँ शिकायत दर्ज कर सकते हैं।",
            "Merchant ko UPI confirmation nahi mila. Merchant payments team se check karane ke liye yahan complaint raise kar sakte hain.",
        ),
    ),
    "CARD-02": Article(
        "card",
        "Declined card purchase without debit",
        (
            "Ask card support to review the declined purchase. The complaint should describe a declined payment without a debit.",
            "कार्ड सहायता टीम से अस्वीकृत भुगतान की जाँच करने को कहें। शिकायत में बताएँ कि भुगतान अस्वीकृत हुआ और राशि नहीं कटी।",
            "Card support se declined purchase check karne ko kahein. Complaint mein batayein ki payment decline hua aur paise nahi kate.",
        ),
    ),
    "KYC-01": Article(
        "kyc",
        "KYC residential address change",
        (
            "Ask KYC support which address update process applies to you. You can request help here without sharing your address or identity documents in chat.",
            "केवाईसी सहायता टीम से पता बदलने की प्रक्रिया पूछें। चैट में पता या पहचान पत्र साझा किए बिना यहाँ मदद माँग सकते हैं।",
            "KYC support se address update ka process poochhein. Yahan chat mein address ya ID documents share kiye bina help maang sakte hain.",
        ),
    ),
}


@dataclass(frozen=True)
class Context:
    key: str
    title: str
    revision: int
    language: str
    step: str

    def citation(self):
        return {
            "id": self.key,
            "title": self.title,
            "revision": self.revision,
            "edition": EDITION,
            "excerpt": self.step,
        }


def context(dialogue, ranking, documents):
    if not ranking:
        return None
    key = ranking[0]
    article = GUIDE.get(key)
    record = documents.get(key)
    if not article or article.issue != dialogue.issue or not record or not record["active"]:
        return None
    if BY_ID[key].section.topics != (dialogue.facts.get("product"),):
        return None
    return Context(
        key,
        article.title,
        record["version"],
        dialogue.language,
        article.steps[LANGUAGES.index(dialogue.language)],
    )
