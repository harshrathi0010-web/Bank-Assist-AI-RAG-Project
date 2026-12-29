"""Compare chat decisions and a separate, unfiltered retrieval experiment."""

import json
import platform
import re
from contextlib import closing
from datetime import UTC, datetime
from functools import partial
from threading import Lock
from time import perf_counter

from ..conversation.guardrails import inspect
from ..conversation.intent import normalize_terms
from ..conversation.pipeline import Pipeline
from ..conversation.retrieval import Search
from ..lab import ollama
from ..lab.fixtures import BY_ID
from ..lab.memory import Monitor
from .metrics import gaps, summarize
from .replay import replay
from .suite import LANGS, PATH, load

# No case IDs, expected issue, or inferred topic are used to expand a search.
# This experiment uses only the checked-in fictional text, never live input.
TERMS = (
    (r"एटीएम|\batm\b", "atm withdrawal"),
    (
        r"नकद|पैसे नहीं निकल|paise (?:nahi|nhi) nikl|cash|notes|nikl|paise (?:nahi|nhi) aay",
        "cash money",
    ),
    (r"यूपीआई|\bupi\b", "upi payment"),
    (r"दुकान|व्यापारी|विक्रेता|duka|store|shop|vendor|seller|क्यूआर|\bqr\b", "merchant shop"),
    (r"पुष्टि|सूचना|संदेश|confirm", "confirmation"),
    (
        r"प्राप्तकर्ता|दोस्त|व्यक्ति|भाई|बहन|पापा|माँ|person|friend|receiver|recipient|dost|mother|father|sister|brother|bhai|behen|mummy|papa",
        "person beneficiary transfer",
    ),
    (r"कार्ड|\bcard\b", "card purchase"),
    (r"अस्वी|डिक्लाइन|रिजेक्ट|ठुकरा|नामंजूर|declin|reject|refused", "declined terminal"),
    (r"पता|add?ress?|pata", "address"),
    (r"\bkyc\b", "kyc"),
)


def expand(text):
    value = normalize_terms(text)
    return " ".join([value] + [term for pattern, term in TERMS if re.search(pattern, value)])


def probe(case, search):
    result, query = inspect(case.text)
    if result != "ok":
        return {}, None
    start = perf_counter()
    ranks = search.rankings(None, query, expand=expand(query))
    return ranks, round((perf_counter() - start) * 1000, 3)


def baseline(cases, digest):
    data = json.loads(PATH.with_name("baseline.json").read_text(encoding="utf-8"))
    ids = {f"{c.key}/{c.language}" for c in cases if c.split == "development"}
    if (
        data["digest"] != digest
        or data["mode"] != "lite"
        or data["split"] != "development"
        or len(ids) != data["count"]
        or not set(data["misses"]) <= ids
    ):
        raise ValueError("Suite changed. Re-establish the baseline before comparing scores.")
    return data


def wording_probe(cases, search):
    # One fixed, bounded local call after the main comparison. A model failure
    # remains visible even when a valid deterministic response is available.
    sample = next(c for c in cases if c.key.startswith("A") and c.language == "hinglish")
    timing = {}
    pipeline = Pipeline(search, partial(ollama.compose, timings=timing), Lock())
    row = replay(sample, pipeline)
    return dict(
        model=ollama.MODEL,
        case=sample.key,
        language=sample.language,
        method=row["method"],
        accepted=row["ok"] and row["method"] == "qwen",
        elapsed_ms=row["elapsed_ms"],
        timing=timing,
    )


def evaluate(mode, split, *, qwen=False):
    cases, digest = load()
    before = baseline(cases, digest)
    archived = json.loads(PATH.with_name("validation.json").read_text(encoding="utf-8"))
    if archived["digest"] != digest:
        raise ValueError("Validation record belongs to a different suite.")
    selected = [c for c in cases if split in {"all", c.split}]
    if not selected:
        raise ValueError("Unknown split.")
    methods = ["bm25", "vector", "hybrid", "expanded"]
    if mode == "rerank":
        methods.append("reranked")
    rows = []
    with Monitor() as memory:
        start = perf_counter()
        with closing(Search(mode)) as search:
            search.prepare()
            setup_ms = round((perf_counter() - start) * 1000, 3)
            pipeline = Pipeline(search, None, Lock())
            for case in selected:
                hits = search.cache_hits
                row = replay(case, pipeline)
                row["cached"] = search.cache_hits > hits
                row["ranks"], row["search_ms"] = probe(case, search) if case.guided else ({}, None)
                row["baseline"] = (
                    f"{case.key}/{case.language}" not in before["misses"]
                    if case.split == "development" and mode == "lite"
                    else None
                )
                rows.append(row)
            wording = wording_probe(selected, search) if qwen else None
    summary = summarize(rows, methods)
    by_split = {
        name: summarize([r for r in rows if r["split"] == name], methods)
        for name in ("development", "validation")
        if split in {"all", name}
    }
    warnings = [
        f"{name} / {reason}"
        for name, part in by_split.items()
        for reason in gaps(part, methods[-1])
    ]
    if wording and not wording["accepted"]:
        warnings.append("Local Qwen sample unavailable or rejected")
    return dict(
        schema=1,
        generated=datetime.now(UTC).isoformat(timespec="seconds"),
        mode=mode,
        split=split,
        digest=digest,
        python=platform.python_version(),
        os=platform.system(),
        sources=len(BY_ID),
        setup_ms=setup_ms,
        memory=memory.summary(),
        baseline_commit=before["commit"],
        first_validation=archived["results"][mode],
        summary=summary,
        by_split=by_split,
        by_language={
            lang: summarize([r for r in rows if r["language"] == lang], methods) for lang in LANGS
        },
        wording=wording,
        warnings=warnings,
        rows=rows,
    )
