"""Fictional support topics for search experiments. No policy, answers or real tickets."""

import hashlib

from ..catalog import Topic
from ..layouts import SectionText
from ..passages import Passage

# These descriptions are written independently of the evaluation prompts.
_CARDS: tuple[tuple[str, Topic, str, str], ...] = (
    (
        "ATM-01",
        "atm",
        "ATM withdrawal without cash",
        "The cash machine dispensed no money during a withdrawal. The account shows a debit.",
    ),
    (
        "ATM-02",
        "atm",
        "Card retained by the machine",
        "The ATM kept the debit card instead of returning it when the session ended.",
    ),
    (
        "ATM-03",
        "atm",
        "Finding a terminal identifier",
        "A visitor needs the ATM number or machine identifier for a complaint.",
    ),
    (
        "UPI-01",
        "upi",
        "Transfer to a person",
        "A UPI transfer was debited from the sender but the intended beneficiary has no credit.",
    ),
    (
        "UPI-02",
        "upi",
        "Merchant confirmation missing",
        "A customer paid a shop using a UPI QR code. The merchant did not receive payment confirmation.",
    ),
    (
        "UPI-03",
        "upi",
        "Checking pending status",
        "The UPI app still shows a transaction as processing. The final payment status is unknown.",
    ),
    (
        "CARD-01",
        "cards",
        "Refund after a cancelled order",
        "An online store cancelled an order. A refund to the payment card has not appeared.",
    ),
    (
        "CARD-02",
        "cards",
        "Declined card at checkout",
        "The shop terminal declined the card at the point of sale. The purchase could not go through.",
    ),
    (
        "CARD-03",
        "cards",
        "Card statement billing cycle",
        "A cardholder wants to understand the statement generation date and the billing period.",
    ),
    (
        "KYC-01",
        "kyc",
        "Address change",
        "A customer moved home and wants to update the residential address on the KYC record.",
    ),
    (
        "KYC-02",
        "kyc",
        "Acknowledgment of submitted documents",
        "A customer submitted KYC documents and is looking for proof that the bank received them.",
    ),
    (
        "KYC-03",
        "kyc",
        "Periodic review without changes",
        "The bank requested a periodic KYC update. All existing personal details are unchanged.",
    ),
    (
        "SAFE-01",
        "fraud",
        "Recognising a suspicious link",
        "A training example about spotting fake bank messages with links to imitation websites.",
    ),
    (
        "SAFE-02",
        "fraud",
        "One time password awareness",
        "A training example on protecting an OTP when a caller asks for the verification code.",
    ),
    (
        "SAFE-03",
        "fraud",
        "Screen sharing awareness",
        "A training example about remote access applications that allow another person to see the screen.",
    ),
)


def _card(key: str, topic: Topic, title: str, text: str) -> Passage:
    return Passage(
        id=key,
        source_id="SYNTHETIC",
        publisher="BankAssist lab",
        edition="demo-v1",
        title=title,
        url=f"urn:bankassist:synthetic:{key}",
        sha256=hashlib.sha256(f"{topic}\n{title}\n{text}".encode()).hexdigest(),
        scope_note="Invented search example only",
        review_status="candidate",
        section=SectionText(key, (topic,), (), title, text),
    )


CARDS = tuple(_card(*row) for row in _CARDS)
BY_ID = {card.id: card for card in CARDS}


def document_text(key: str) -> str:
    section = BY_ID[key].section
    return f"{section.heading}. {section.text}"
