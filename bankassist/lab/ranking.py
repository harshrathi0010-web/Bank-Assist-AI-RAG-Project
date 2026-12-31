"""Policy-free ranking comparisons. All output IDs refer to fictional topics."""

import re
from collections import Counter
from collections.abc import Callable
from time import perf_counter_ns

from ..catalog import Topic
from ..search import BM25, review_gate
from .fixtures import BY_ID, CARDS, document_text
from .models import CrossEncoder, Encoder

# These are deliberately small demonstration stops, not a production classifier.
_URGENT = re.compile(
    r"मैंने नहीं|मेरी अनुमति के बिना|धोखा|ठगी|अनधिकृत|मेरे बिना|"
    r"maine (?:nahi|nahin|nhi)|bina (?:meri )?(?:permission|ijaazat)|"
    r"unknown (?:upi|transaction)|did not (?:send|pay)|wasn['’]t me|someone else used|"
    r"(?:shared|gave|sent) (?:my |the )?otp|otp (?:de diya|बता दिया)"
)
_PARTIAL = re.compile(r"आधे|कम नकद|दो बार|aadhe|aadha|do baar|kam cash|half (?:the )?cash")
_UPI_DETAIL = re.compile(
    r"person|recipient|beneficiary|transfer|friend|sister|brother|shop|store|merchant|"
    r"vendor|qr|pending|processing|stuck|duka{1,2}n|dost|bhai|behen|atka|"
    r"दोस्त|भाई|बहन|प्राप्तकर्ता|दुकान|व्यापारी|लंबित|अटका|ट्रांसफर"
)


def stop_reason(query: str) -> str | None:
    text = " ".join(query.casefold().split())
    if len(query) > 500 or not text:
        raise ValueError("Enter 1–500 characters of synthetic text")
    reason = review_gate(text)
    if reason == "urgent_review" or _URGENT.search(text):
        return "urgent_review"
    if reason or _PARTIAL.search(text):
        return "outside_scope"
    if ("upi" in text or "यूपीआई" in text) and not _UPI_DETAIL.search(text):
        return "clarify_payment_type"
    if not re.search(
        r"atm|एटीएम|cash|नकद|withdraw|machine|upi|यूपीआई|भुगतान|payment|qr|"
        r"credit|debit|account|refund|card|कार्ड|statement|kyc|केवाईसी|address|पता|"
        r"otp|ओटीपी|password|website|link|लिंक|sms|screen|स्क्रीन|bank|बैंक|दस्तावेज",
        text,
    ):
        return "insufficient_evidence"
    return None


def fuse(keyword: list[str], vector: list[str]) -> list[str]:
    """Reciprocal rank fusion. Prefer vector order on ties, then a stable ID."""
    scores = Counter()
    for ranking in (keyword, vector):
        for rank, key in enumerate(dict.fromkeys(ranking), start=1):
            scores[key] += 1 / (60 + rank)
    dense_order = {key: i for i, key in enumerate(vector)}

    def order(key: str):
        return -scores[key], dense_order.get(key, len(vector)), key

    return sorted(scores, key=order)[:5]


class Experiment:
    def __init__(
        self,
        dense: Callable,
        reranker: CrossEncoder | None = None,
        *,
        encoder: Encoder | None = None,
    ):
        self.encoder = encoder
        self.bm25 = BM25(CARDS)
        self.dense = dense
        self.reranker = reranker

    def compare(self, query: str, topic: Topic | None = None) -> dict:
        reason = stop_reason(query)
        if reason:
            return {"status": reason, "rankings": {}, "time_us": {}}

        start = perf_counter_ns()
        keywords = [hit.passage.id for hit in self.bm25.search(query, topic=topic)]
        first = perf_counter_ns()
        vectors = self.dense(query, topic)
        second = perf_counter_ns()
        fused = fuse(keywords, vectors)
        third = perf_counter_ns()
        ranks = {"bm25": keywords, "vector": vectors, "hybrid": fused}
        times = {"bm25": first - start, "vector": second - first, "hybrid": third - start}

        if self.reranker is not None and fused:
            scores = self.reranker.score(query, [document_text(key) for key in fused])
            pairs = zip(fused, scores, strict=True)
            ranks["reranked"] = [k for k, _ in sorted(pairs, key=lambda pair: -pair[1])]
            times["reranked"] = perf_counter_ns() - start

        return {
            "status": "synthetic_only" if fused else "insufficient_evidence",
            "rankings": ranks,
            "time_us": {k: round(v / 1000, 1) for k, v in times.items()},
        }


def describe(result: dict) -> dict:
    """Resolve titles only for the synthetic corpus. Do not echo or log the query."""
    order = result["rankings"].get("hybrid", [])
    return {**result, "candidates": [{"id": key, "title": BY_ID[key].title} for key in order]}
