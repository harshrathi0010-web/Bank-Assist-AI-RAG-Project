"""Compile one fictional conversation into a portable lesson with real route outcomes."""

import json
from pathlib import Path

from .complaints import Complaint, assess

EXAMPLE = "UPI se paise kat gaye"


def conversation(lookup) -> dict:
    # Expand only fixed answers to this one exercise. An unexpected question
    # loop must fail the export rather than recursively grow the file.
    def visit(facts):
        result = assess(Complaint(text=EXAMPLE, language="hinglish", facts=facts), lookup)
        hit = result["citation"]
        step = {
            "route": result["route"],
            "reason": result["reason"],
            "citation": f"{hit['source']} · {hit['locator']}" if hit else None,
            "answers": facts,
            "question": None,
            "choices": [],
        }
        if q := result["question"]:
            field = q["field"]
            if field in facts or len(facts) >= 6:
                raise ValueError("Unexpected repeated practice question")
            step["question"] = q["text"]
            step["field"] = field
            options = q["options"]
            if field == "incident":
                options = [{"value": "2026-12-15", "label": "15 Dec 2026"}, *options]
            for option in options:
                following = visit({**facts, field: option["value"]})
                step["choices"].append({"label": option["label"], "step": following})
        return step

    return visit({})


def render_practice(lookup, report: dict) -> bytes:
    sample = {
        "complaint": EXAMPLE,
        "start": conversation(lookup),
        "counts": {k: report[k] for k in ("conversations", "matched", "stop_count", "stopped")},
    }
    escaped = json.dumps(sample, ensure_ascii=True).replace("<", r"\u003c")
    template = Path(__file__).with_name("practice.html").read_text(encoding="utf-8")
    return template.replace("/*SCENARIO*/", escaped).encode()
