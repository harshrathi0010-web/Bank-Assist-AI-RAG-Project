"""Fictional training handbook only. No bank PDF can satisfy this registry."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from typing import Literal

from .draft import RULES, VERSION
from .fixtures import BY_ID

# A reproducible exercise with a fixed review clock and fictional access context.
SNAPSHOT = date(2026, 12, 21)
BANK = "BankAssist Training Bank (fictional)"
AUTHORITY = "BankAssist demo handbook"


@dataclass(frozen=True)
class Record:
    key: str
    product: str
    row: int
    fingerprint: str
    bank: str = BANK
    scope: str = "domestic-retail-demo"
    authority: str = AUTHORITY
    edition: str = VERSION
    page: int = 1
    audience: str = "training-executive"
    decision: Literal["demo_only", "candidate", "withdrawn"] = "demo_only"
    start: date = date(2026, 1, 1)
    end: date = date(2026, 12, 31)


# Fingerprints pin the synthetic passage, conditions, team and wording together.
HANDBOOK = (
    Record("ATM-01", "atm", 1, "dc846da14a098bb0adf59ca44284a563b3f54c302555854fd58329ed521388fe"),
    Record("UPI-01", "upi", 2, "f4960878aef6982a56e1b5fd139cd66f5eb5cd988e60ac96850e8074b6c2935a"),
    Record("UPI-02", "upi", 3, "36ad5f4ee71dbedaf8bc77e0582cced13b27de4b080aad6677f573a5e669b387"),
    Record(
        "CARD-02", "cards", 4, "0c1ab1a17e6418641fa68bdd03d2384239a7ff2f2f5998ae3b721fd581c39f03"
    ),
    Record("KYC-01", "kyc", 5, "4ee34c1ccf849bb0a68905c754475ef0a62f41ed721dd395c879f7b623ae8328"),
)


def check(
    key: str,
    product: str,
    incident: date,
    records: tuple[Record, ...],
    *,
    as_of: date = SNAPSHOT,
) -> tuple[dict | None, str | None]:
    """Check the winning topic against the exercise context. Dates include both endpoints."""
    card, rule = BY_ID.get(key), RULES.get(key)
    if not card or not rule or card.source_id != "SYNTHETIC" or card.edition != VERSION:
        return None, "ineligible_source"
    if card.section.topics != (product,) or incident > as_of:
        return None, "inapplicable_context"

    matches = [
        row
        for row in records
        if row.key == key
        and row.bank == BANK
        and row.product == product
        and row.scope == "domestic-retail-demo"
        and row.authority == AUTHORITY
        and row.audience == "training-executive"
        and row.start <= incident <= as_of <= row.end
    ]
    if not matches:
        return None, "no_applicable_evidence"
    # Never break a tie by rank or use a second revision after withdrawal.
    if len(matches) != 1:
        return None, "conflicting_evidence"
    row = matches[0]
    if row.decision != "demo_only":
        return None, "evidence_not_released"
    reference = next((r for r in HANDBOOK if r.key == key), None)
    if reference is None:
        return None, "unregistered_rule"
    passage_hash = hashlib.sha256(
        f"{product}\n{card.title}\n{card.section.text}".encode()
    ).hexdigest()
    digest = hashlib.sha256(
        json.dumps(
            [key, card.edition, card.sha256, sorted(rule.required), rule.team, rule.step]
        ).encode()
    ).hexdigest()
    if (
        card.sha256 != passage_hash
        or card.section.heading != card.title
        or card.url != f"urn:bankassist:synthetic:{key}"
        or row.edition != VERSION
        or (row.page, row.row) != (reference.page, reference.row)
        or row.fingerprint != reference.fingerprint
        or digest != row.fingerprint
    ):
        return None, "changed_evidence"
    return {
        "bank": row.bank,
        "product": product,
        "scope": row.scope,
        "access": row.audience,
        "authority": row.authority,
        "edition": row.edition,
        "page": row.page,
        "row": row.row,
        "reference": f"docs/demo-handbook.md#{key.lower()}",
        "valid_from": row.start.isoformat(),
        "valid_to": row.end.isoformat(),
        "decision": row.decision,
        "fingerprint": digest,
    }, None
