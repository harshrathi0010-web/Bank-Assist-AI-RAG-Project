"""Self-contained, offline report. No external reviewer text is embedded."""

import json
from pathlib import Path

from .probes import LANGUAGES
from .suite import diagnostic_rows


def render(report, suite) -> bytes:
    questions = {}
    if not suite.external:
        for case in suite.cases:
            if case.route == "evidence_review":
                questions[case.key] = dict(zip(LANGUAGES, case.prompts, strict=True))
        for key, _, _, *texts in diagnostic_rows():
            questions[key] = dict(zip(LANGUAGES, texts, strict=True))
    template = Path(__file__).with_name("ranking.html").read_text(encoding="utf-8")
    payload = json.dumps(
        {"report": report, "questions": questions},
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return template.replace("__RANKING__", payload.replace("<", r"\u003c")).encode()
