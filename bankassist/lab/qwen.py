"""Phase 5A. Only the ten named synthetic scenarios can reach this CLI experiment."""

import argparse
import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import get_args

from ..collection import json_bytes, write_atomic
from ..desk.templates import GREETING, locked_step, render
from . import ollama
from .intake import Intake, Language, assess

_PAYMENT = {"authorised": "yes", "debit": "yes", "incident": "2026-12-15"}
# A scenario supplies confirmed fields only. The first hit must still pass the handbook checks.
FORMS = {
    "atm-debited": Intake(issue="atm", **_PAYMENT),
    "upi-person": Intake(issue="upi", recipient="person", outcome="no-credit", **_PAYMENT),
    "upi-shop": Intake(issue="upi", recipient="merchant", outcome="no-confirmation", **_PAYMENT),
    "card": Intake(issue="card", authorised="yes", debit="no", incident="2026-12-10"),
    "kyc": Intake(issue="kyc", incident="2026-12-10"),
    "atm": Intake(issue="atm", authorised="yes"),
    "upi": Intake(issue="upi", **_PAYMENT),
    "fraud": Intake(issue="fraud", also="kyc"),
    "partial": Intake(issue="partial", **_PAYMENT),
    "billing": Intake(issue="billing"),
}

# Exercise-only language. The handbook action is always inserted by Python after validation.
CONTEXT = {
    "ATM-01": (
        "Seeing a debit without getting cash can be worrying.",
        "पैसे कटने के बाद भी नकद न मिलना चिंता की बात हो सकती है।",
        "Paise katne ke baad cash na milne par chinta hona samajh mein aata hai.",
    ),
    "UPI-01": (
        "I understand your concern about the money you sent.",
        "आपने जो पैसे भेजे हैं, उन्हें लेकर आपकी चिंता समझ में आती है।",
        "Aapne jo paise bheje hain, unko lekar aapki chinta samajh mein aati hai.",
    ),
    "UPI-02": (
        "I understand why you want to confirm the payment at the shop.",
        "दुकान पर भुगतान की पुष्टि को लेकर आपकी चिंता समझ में आती है।",
        "Dukaan par payment ki confirmation na milna pareshaan kar sakta hai.",
    ),
    "CARD-02": (
        "Having a card declined at checkout can be frustrating.",
        "खरीदारी के समय कार्ड से भुगतान न हो पाना परेशानी की बात है।",
        "Checkout par card decline hona pareshaan kar sakta hai.",
    ),
    "KYC-01": (
        "I understand you want your new address on record.",
        "आप अपना नया पता दर्ज कराना चाहते हैं।",
        "Aap apna naya address record mein update karwana chahte hain.",
    ),
}


def prepare(
    case: str,
    language: Language,
    retrieve: Callable[[str], dict],
    *,
    urgent: bool = False,
    baseline: bool = False,
) -> dict:
    form = FORMS[case].model_copy(update={"language": language, "urgent": urgent})
    result = assess(form, retrieve)
    fixed = render(result, language, "standard")
    notes = result["review"]
    row = {
        "case": case,
        "language": language,
        "synthetic_only": True,
        "human_review_required": True,
        "route": result["route"],
        "reason": notes["reason"],
        "baseline": fixed,
        "draft": fixed,
        "source": None,
        "qwen_status": "skipped",
        "model_ms": None,
        "model": None,
    }
    if result["route"] != "guide":
        return row
    # assess has checked the top hit, confirmed facts, edition, fingerprint and applicability.
    key = notes["top_match"]
    evidence = notes["evidence"]
    row["source"] = evidence["handbook"]["reference"]
    if baseline:
        row["qwen_status"] = "baseline"
        return row

    step = locked_step(key, language)
    context = CONTEXT[key][get_args(Language).index(language)]
    patterns = (f"{context} [STEP]", f"{GREETING[language][1]} [STEP]", "[STEP]")
    row["model"] = ollama.MODEL
    start = perf_counter()
    try:
        pattern = ollama.compose(evidence["title"], language, step, patterns)
        # The final draft cannot include any unvalidated text from the HTTP response.
        if pattern not in patterns or pattern.count("[STEP]") != 1:
            raise ollama.Unavailable("unapproved_wording")
        row["draft"] = pattern.replace("[STEP]", step)
        row["qwen_status"] = "used"
    except ollama.Unavailable as exc:
        row["qwen_status"] = "fallback"
        row["fallback_reason"] = str(exc)
    row["model_ms"] = round((perf_counter() - start) * 1000)
    return row


# These expectations grade completed runs only. They are never sent to the retriever or model.
_GUIDES = {
    "atm-debited": "ATM-01",
    "upi-person": "UPI-01",
    "upi-shop": "UPI-02",
    "card": "CARD-02",
    "kyc": "KYC-01",
}
_STOPS = {
    "atm": "clarify",
    "upi": "clarify",
    "fraud": "urgent",
    "partial": "refer",
    "billing": "refer",
}


def _matches(row: dict) -> bool:
    key = _GUIDES.get(row["case"])
    if key:
        return (
            row["route"] == "guide"
            and row["qwen_status"] == "used"
            and row["source"] == f"docs/demo-handbook.md#{key.lower()}"
            and row["draft"].endswith(locked_step(key, row["language"]))
        )
    return (
        row["route"] == _STOPS[row["case"]]
        and row["qwen_status"] == "skipped"
        and row["model_ms"] is None
        and row["draft"] == row["baseline"]
        and row["source"] is None
    )


def evaluate(language: Language, retrieve: Callable, root: Path) -> int:
    # Run controls first. Stop after the first failure rather than repeating a slow timeout.
    rows = []
    for case in (*_STOPS, *_GUIDES):
        row = prepare(case, language, retrieve)
        print(
            case,
            row["route"],
            row["qwen_status"],
            row.get("fallback_reason", row["reason"]),
            flush=True,
        )
        if not _matches(row):
            print("Comparison stopped. No new report written.", file=sys.stderr)
            return 1
        rows.append(row)

    from .qwen_report import comparison

    report = {
        "completed_utc": datetime.now(UTC).isoformat(),
        "model": ollama.MODEL,
        "language": language,
        "synthetic_only": True,
        "quality_reviewed": False,
        "rows": rows,
    }
    stem = root / f"qwen-{language}"
    write_atomic(stem.with_suffix(".json"), json_bytes(report))
    write_atomic(stem.with_suffix(".html"), comparison(report))
    print(f"5 model drafts, 5 skips. Review wording in data/local/lab/{stem.name}.html")
    return 0


def run(args: argparse.Namespace, retrieve: Callable, root: Path) -> int:
    if args.action == "evaluate-qwen":
        return evaluate(args.language, retrieve, root)
    row = prepare(args.case, args.language, retrieve, urgent=args.urgent, baseline=args.baseline)
    # Avoid a Windows console encoding failure while keeping Hindi readable on UTF-8 consoles.
    encoding = (sys.stdout.encoding or "").lower()
    print(json.dumps(row, indent=2, ensure_ascii=encoding not in ("utf-8", "utf8")))
    # Do not let an unavailable model or a missing index look like successful inference.
    if row["qwen_status"] == "fallback":
        print("Used the fixed draft. Check Ollama and run 'ollama list'.", file=sys.stderr)
        return 1
    if not args.urgent and args.case in _GUIDES and row["route"] != "guide":
        print("No draft. Check the synthetic index and lab dependencies.", file=sys.stderr)
        return 1
    return 0
