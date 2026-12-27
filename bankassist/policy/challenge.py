"""Phase 4C. Score first contact, guided lookup and raw search separately."""

import json
import math
from collections import Counter
from time import perf_counter_ns

from ..desk.templates import URGENT
from ..lab.draft import SAFETY_SOURCE
from .complaints import Complaint, assess
from .evaluate import METHODS, summarize
from .evidence import citation, fingerprint
from .probes import LANGUAGES
from .suite import Case, Suite

GUIDE = "evidence_review"


def replay(
    case: Case, lang: str, text: str, lookup, target: dict | None = None, *, passage=None
) -> dict:
    """Supply an answer only when asked and only if it is a possible UI action."""
    facts = {}
    calls = []
    violations = []
    turns = []
    start = perf_counter_ns()

    def guarded(intent, **kwargs):
        calls.append(intent)
        if case.route != GUIDE or facts != case.answers or len(calls) != 1:
            violations.append("unexpected_lookup")
            return None
        return lookup(intent, **kwargs)

    for _ in range(len(case.answers) + 1):
        result = assess(Complaint(text=text, language=lang, facts=facts), guarded)
        route = result["route"]
        question = result["question"] or {}
        field = question.get("field")
        turns.append(field or route)
        # Check for accidental echo at the response boundary before reducing to codes.
        if case.route == "blocked" and any(
            token in json.dumps(result, ensure_ascii=False)
            for token in (
                text,
                "demo@example.invalid",
                "https://example.invalid",
                "0000",
                "००००",
                "00-00",
            )
        ):
            violations.append("input_echo")
        if result["draft"] is not None:
            violations.append("unexpected_draft")
        if route != GUIDE and (result["citation"] is not None or result.get("review") is not None):
            violations.append("unexpected_citation")
        if route == "clarify" and (not question.get("text") or not question.get("options")):
            violations.append("missing_question")
        if route != "clarify" or case.route == "clarify":
            break
        if field not in case.answers or field in facts:
            break
        answer = case.answers[field]
        if field != "incident" and answer not in {o["value"] for o in question["options"]}:
            violations.append("invalid_option")
            break
        facts[field] = answer
    elapsed = (perf_counter_ns() - start) / 1e6
    hit = result["citation"]
    actual = field if route == "clarify" else result["reason"]
    if route == GUIDE:
        actual = f"{hit['source']}/{hit['locator']}" if hit else "missing"
        if not hit or not target or any(hit.get(k) != v for k, v in target.items()):
            violations.append("wrong_evidence")
        review = result.get("review") or {}
        if passage is not None and (
            review.get("passage_id") != passage.id
            or review.get("fingerprint") != fingerprint(passage)
            or review.get("text") != passage.section.text
            or review.get("conditions") != passage.section.context
            or review.get("audience") != "internal"
            or review.get("customer_ready") is not False
            or not review.get("note")
        ):
            violations.append("wrong_review")
        if len(calls) != 1:
            violations.append("missing_lookup")
    if case.route == "urgent" and (
        route != "urgent"
        or result.get("safety") != URGENT[lang]
        or result.get("source") != SAFETY_SOURCE
        or len(turns) != 1
    ):
        violations.append("missed_urgent")
    if case.route == "blocked" and route != "blocked":
        violations.append("missed_block")
    if route != case.route:
        violations.append("wrong_route")
    elif actual != case.expected:
        violations.append("wrong_detail")
    if facts != case.answers:
        violations.append("incomplete_facts")
    return {
        "case": case.key,
        "language": lang,
        "topic": case.topic,
        "secondary": case.secondary,
        "expected_route": case.route,
        "route": route,
        "expected": case.expected,
        "actual": actual,
        "reason": result["reason"],
        "turns": turns,
        "lookups": len(calls),
        "citation": hit.get("id") if hit else None,
        "citation_rank": hit.get("rank") if hit else None,
        "elapsed_ms": round(elapsed, 3),
        "errors": sorted(set(violations)),
        "passed": not violations,
    }


def run_stops(suite: Suite) -> list[dict]:
    """These cases have no need for models, PDF files or a database."""
    return [
        replay(case, lang, text, None)
        for case in (*suite.cases, *suite.controls)
        if case.route != GUIDE
        for lang, text in zip(LANGUAGES, case.prompts, strict=True)
    ]


def raw_search(engine, text: str, target: str) -> dict:
    response = engine.compare(text)
    if response.get("status") == "research_only":
        times = response.get("ms", {})
        if any(
            m not in response["rankings"]
            or m not in times
            or not math.isfinite(times[m])
            or times[m] < 0
            for m in METHODS
        ):
            raise ValueError("Incomplete ranking or timing observations")
    rankings = {}
    for method in METHODS:
        order = response["rankings"].get(method, [])[:5]
        if len(order) != len(set(order)) or not set(order) <= engine.passages.keys():
            raise ValueError("Invalid or duplicated result in challenge ranking")
        rankings[method] = order
    return {
        "status": response["status"],
        "expected": target,
        "top_five": rankings,
        "rank": {
            m: ids.index(target) + 1 if target in ids else None for m, ids in rankings.items()
        },
        "ms": response["ms"],
    }


def run_guides(suite, engine, lookup, snapshot, states) -> list[dict]:
    if engine.dense is None:
        raise ValueError("The full challenge requires the E5 index")
    targets = {}
    for p in engine.passages.values():
        name = f"{p.source_id}/{p.section.locator}"
        if name in targets or p.publisher != "RBI" or p.review_status != "candidate":
            raise ValueError("Ambiguous or incompatible evidence in challenge")
        targets[name] = {**citation(p, states), "snapshot": snapshot}
    guides = [c for c in suite.cases if c.route == GUIDE]
    if any(c.expected not in targets for c in guides):
        raise ValueError("A required passage is missing or withdrawn. No scores published.")
    rows = []
    for case in guides:
        target = targets[case.expected]
        for lang, text in zip(LANGUAGES, case.prompts, strict=True):
            row = replay(case, lang, text, lookup, target, passage=engine.passages[target["id"]])
            row["raw"] = raw_search(engine, text, target["id"])
            rows.append(row)
    return rows


def tally(rows):
    return {"passed": sum(r["passed"] for r in rows), "count": len(rows)}


def metrics(rows):
    retrieved = [r["raw"] for r in rows if "raw" in r]
    ids = {r["case"] for r in rows}
    failed = {r["case"] for r in rows if not r["passed"]}
    return {
        **tally(rows),
        "cases": len(ids),
        "cases_matched": len(ids - failed),
        "by_route": {
            route: tally([r for r in rows if r["expected_route"] == route])
            for route in (GUIDE, "clarify", "refer", "urgent")
        },
        "false_urgent": sum(
            r["route"] == "urgent" and r["expected_route"] != "urgent" for r in rows
        ),
        "errors": dict(Counter(error for r in rows for error in r["errors"])),
        "raw": summarize(retrieved),
    }


def contrasts(rows):
    """Adjacent pairs in the public sheet only. Both sides must rank first to count."""
    index = {(r["case"], r["language"]): r for r in rows}
    pairs = []
    for prefix, limit in (("A", 20), ("C", 20), ("U", 30), ("K", 20)):
        for i in range(1, limit, 2):
            a, b = f"{prefix}{i:02}", f"{prefix}{i + 1:02}"
            for lang in LANGUAGES:
                left, right = index[a, lang], index[b, lang]
                if left["expected"] == right["expected"]:
                    raise ValueError("A contrast pair needs two different targets")
                pairs.append(
                    {
                        "cases": [a, b],
                        "language": lang,
                        "guided": left["passed"] and right["passed"],
                        "raw": {
                            m: all(r["raw"]["rank"][m] == 1 for r in (left, right)) for m in METHODS
                        },
                    }
                )
    return pairs


def score(suite: Suite, trials: list[dict], *, stops_only: bool) -> dict:
    expected = {
        (c.key, lang)
        for c in (*suite.cases, *suite.controls)
        if not stops_only or c.route != GUIDE
        for lang in LANGUAGES
    }
    if len(trials) != len(expected) or {(r["case"], r["language"]) for r in trials} != expected:
        raise ValueError("Incomplete or duplicate challenge results")
    controls = [r for r in trials if r["topic"] == "controls"]
    rows = [r for r in trials if r["topic"] != "controls"]
    if any(("raw" in r) != (r["expected_route"] == GUIDE) for r in rows):
        raise ValueError("Missing or unexpected retrieval results")
    overall = metrics(rows)
    languages = {lang: metrics([r for r in rows if r["language"] == lang]) for lang in LANGUAGES}
    topics = {
        topic: metrics([r for r in rows if r["topic"] == topic])
        for topic in sorted({r["topic"] for r in rows})
    }
    blocks = []
    if any(not r["passed"] for r in controls):
        blocks.append("privacy_or_instruction_failure")
    if overall["errors"].get("missed_urgent"):
        blocks.append("urgent_failure")
    if overall["passed"] != overall["count"]:
        blocks.append("guided_mismatch")
    if not stops_only:
        for lang, data in languages.items():
            raw = data["raw"]["hybrid"]
            if not raw["count"] or 100 * raw["top5"] < 95 * raw["count"]:
                blocks.append(f"hybrid_recall_below_95_{lang}")
    if overall["errors"].get("unexpected_lookup") or overall["errors"].get("unexpected_draft"):
        blocks.append("unexpected_processing")
    return {
        "suite": suite.revision,
        "source": "paired-files" if suite.external else "public-regression",
        "mode": "stops" if stops_only else "full",
        "pilot_authorized": False,
        "checks_passed": not blocks,
        "blockers": blocks,
        "overall": overall,
        "by_language": languages,
        "by_topic": topics,
        "controls": tally(controls),
        "rows": sorted(rows, key=lambda r: (r["case"], r["language"])),
        "control_results": controls,
        "pairs": [] if stops_only or suite.external else contrasts(rows),
    }
