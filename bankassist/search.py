"""A small, inspectable BM25 baseline for research on local candidates."""

import math
import re
from collections import Counter
from dataclasses import dataclass

from .catalog import Topic
from .passages import Passage

# A small, explicit English vocabulary. This is lexical expansion only.
_ALIASES = {"recipient": "beneficiary", "sent": "transfer", "shop": "merchant"}
_STOP = frozenset(
    "a an and are as at be by for from has have i in is it me my of on or that the to was with".split()
)
# A payment channel by itself does not describe an incident.
_BROAD = frozenset(
    "upi atm atms card cards kyc account debit debited payment transaction failed no not".split()
)


def tokens(text: str) -> list[str]:
    return [word for word in re.findall(r"[^\W_]+", text.casefold()) if word not in _STOP]


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


def review_gate(query: str) -> str | None:
    """A few conservative stops for the research demo, never a fraud classifier."""
    text = " ".join(query.casefold().replace("’", "'").split())
    if not text:
        raise ValueError("Provide search terms")
    if re.search(
        r"\b(unauthori[sz]ed|unrecogni[sz]ed|unknown debit|stolen|scam|phishing|"
        r"not (?:mine|me|authori[sz]ed)|(?:did not|didn't) (?:authori[sz]e|make|recogni[sz]e)|"
        r"(?:don't|do not) recogni[sz]e|fraud(?:ulent)?)\b",
        text,
    ):
        return "urgent_review"
    # Rechecking a statement does not imply a second debit.
    text = re.sub(r"\b(?:checked|looked|verified) twice\b", "", text)
    if re.search(
        r"\b(partial(?:ly)?|part of|only some|less cash|short cash|duplicate|twice)\b", text
    ):
        return "outside_scope"
    return None


class BM25:
    """Compute corpus statistics once. Small enough to score each passage directly."""

    def __init__(self, passages: tuple[Passage, ...]):
        self.passages = passages
        self.counts = []
        self.df = Counter()
        self.lengths = []
        for passage in passages:
            section = passage.section
            # Do not let repeated annex instructions dominate every match.
            words = tokens(" ".join((*section.topics, section.heading, section.text)))
            counts = Counter(words)
            self.counts.append(counts)
            self.df.update(counts.keys())
            self.lengths.append(len(words))
        self.average = sum(self.lengths) / len(passages) if passages else 0

    def search(
        self, query: str, *, topic: Topic | None = None, limit: int = 5, infer_topic: bool = True
    ) -> list[Hit]:
        if not 1 <= limit <= 5:
            raise ValueError("Use a limit between 1 and 5")
        return self.candidates(query, topic=topic, limit=limit, infer_topic=infer_topic)

    def candidates(
        self, query: str, *, topic: Topic | None = None, limit: int = 10, infer_topic: bool = False
    ) -> list[Hit]:
        """Wider internal pool. The public lexical search still returns at most five."""
        if not 1 <= limit <= 10:
            raise ValueError("Use a candidate limit between 1 and 10")
        if not query.strip():
            raise ValueError("Provide search terms")
        words = set(tokens(query))
        # An explicit channel should not surface a different product just
        # because both contain "payment". A caller-supplied filter takes priority.
        if topic is None and infer_topic:
            channels = {"upi", "atm", "kyc"} & words
            if len(channels) == 1:
                topic = next(iter(channels))
            elif not channels and words.intersection({"card", "cards"}):
                topic = "cards"
        words.update({_ALIASES[word] for word in words if word in _ALIASES})
        terms = sorted(words & self.df.keys())
        if not terms:
            return []
        k1, b = 1.5, 0.75
        size = len(self.passages)
        weights = {
            word: math.log1p((size - self.df[word] + 0.5) / (self.df[word] + 0.5)) for word in terms
        }
        hits = []
        for passage, counts, length in zip(self.passages, self.counts, self.lengths, strict=True):
            if topic is not None and topic not in passage.section.topics:
                continue
            if not ((counts.keys() & weights.keys()) - _BROAD):
                continue
            norm = k1 * (1 - b + b * length / self.average)
            score = sum(
                weight * counts[word] * (k1 + 1) / (counts[word] + norm)
                for word, weight in weights.items()
            )
            hits.append(Hit(passage, score))
        return sorted(hits, key=lambda hit: (-hit.score, hit.passage.id))[:limit]
