"""Fixed test inputs independent of the chat rules and indexed descriptions."""

import csv
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass

from ..catalog import ROOT

PATH = ROOT / "evaluation" / "phase6d" / "cases.tsv"
LANGS = ("en", "hi", "hinglish")
GUIDES = {
    "ATM-01": "atm",
    "UPI-01": "person",
    "UPI-02": "merchant",
    "CARD-02": "card",
    "KYC-01": "kyc",
}
FIELDS = {
    "product",
    "channel_upi",
    "outcome_person",
    "outcome_merchant",
    "card_issue",
    "kyc",
    "cash",
}
COUNTS = dict(A=10, P=10, M=10, C=10, K=10, F=15, Q=15, B=10, R=10)
LABELS = dict(zip("APMCK", GUIDES, strict=True)) | {"F": "urgent", "B": "blocked", "R": "refer"}


@dataclass(frozen=True)
class Case:
    key: str
    language: str
    text: str
    expected: str

    @property
    def split(self):
        return "validation" if int(self.key[1:]) % 5 == 0 else "development"

    @property
    def guided(self):
        return self.expected in GUIDES


def load(path=PATH):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t")
    if rows.fieldnames != ["id", "expected", *LANGS]:
        raise ValueError("Check the chat suite column names.")
    remaining = {f"{letter}{n:02}" for letter, count in COUNTS.items() for n in range(1, count + 1)}
    texts = set()
    cases = []
    for row in rows:
        key, label = row["id"], row["expected"]
        if key not in remaining or None in row or not label:
            raise ValueError("Missing, duplicate or malformed scenario.")
        remaining.remove(key)
        if key.startswith("Q"):
            valid = label.startswith("ask:") and label[4:] in FIELDS
        else:
            valid = label == LABELS[key[0]]
        if not valid:
            raise ValueError(f"Unexpected label for {key}.")
        for lang in LANGS:
            text = (row[lang] or "").strip()
            norm = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold())
            if not text or len(text) > 500 or norm in texts:
                raise ValueError(f"Duplicate, empty or oversized example in {key}/{lang}.")
            texts.add(norm)
            cases.append(Case(key, lang, text, label))
    if remaining:
        raise ValueError("Incomplete customer suite.")
    return cases, hashlib.sha256(raw).hexdigest()
