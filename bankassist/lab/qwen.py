"""Phase 5A. Only the ten named synthetic scenarios can reach this CLI experiment."""

import argparse
import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import NamedTuple, get_args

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


def _patterns(key: str, language: Language) -> tuple[str, ...]:
    context = CONTEXT[key][get_args(Language).index(language)]
    return (f"{context} [STEP]", f"{GREETING[language][1]} [STEP]", "[STEP]")


class Wording(NamedTuple):
    title: str
    language: Language
    step: str
    patterns: tuple[str, ...]


def prepare(
    case: str,
    language: Language,
    retrieve: Callable[[str], dict],
    *,
    urgent: bool = False,
    baseline: bool = False,
) -> dict:
    row, request = stage(case, language, retrieve, urgent=urgent)
    if baseline or request is None:
        return row
    return apply_wording(row, request)


def stage(
    case: str,
    language: Language,
    retrieve: Callable[[str], dict],
    *,
    urgent: bool = False,
) -> tuple[dict, Wording | None]:
    """Finish intake and evidence verification before optional model work."""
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
        return row, None
    # assess has checked the top hit, confirmed facts, edition, fingerprint and applicability.
    key = notes["top_match"]
    evidence = notes["evidence"]
    row["source"] = evidence["handbook"]["reference"]
    row["qwen_status"] = "baseline"
    return row, Wording(
        evidence["title"], language, locked_step(key, language), _patterns(key, language)
    )


def apply_wording(baseline: dict, request: Wording, *, choose: Callable | None = None) -> dict:
    """Copy the baseline so benchmark methods cannot affect each other's input."""
    row = baseline.copy()
    row["model"] = ollama.MODEL
    start = perf_counter()
    try:
        pattern = (choose or ollama.compose)(*request)
        # The final draft cannot include any unvalidated text from the HTTP response.
        if pattern not in request.patterns or pattern.count("[STEP]") != 1:
            raise ollama.Unavailable("unapproved_wording")
        row["draft"] = pattern.replace("[STEP]", request.step)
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

    return publish(language, rows, root)


def _stem(language: Language, reuse: bool) -> str:
    return f"qwen-reuse-{language}" if reuse else f"qwen-{language}"


def publish(language: Language, rows: list[dict], root: Path, *, reuse: bool = False) -> int:
    from .qwen_report import comparison

    report = {
        "completed_utc": datetime.now(UTC).isoformat(),
        "model": ollama.MODEL,
        "language": language,
        "synthetic_only": True,
        "quality_reviewed": False,
        "rows": rows,
    }
    _validate_saved(report, language)
    stem = root / _stem(language, reuse)
    write_atomic(stem.with_suffix(".json"), json_bytes(report))
    write_atomic(stem.with_suffix(".html"), comparison(report))
    print(f"5 model drafts, 5 skips. Review wording in data/local/lab/{stem.name}.html")
    return 0


def _validate_saved(report: dict, language: Language) -> None:
    """Check the local exercise format and wording. This cannot prove that a run took place."""
    cases = [*_STOPS, *_GUIDES]
    if (
        report.keys()
        != {"completed_utc", "model", "language", "synthetic_only", "quality_reviewed", "rows"}
        or report["model"] != ollama.MODEL
        or report["language"] != language
        or report["synthetic_only"] is not True
        or report["quality_reviewed"] is not False
        or datetime.fromisoformat(report["completed_utc"]).tzinfo != UTC
        or [row["case"] for row in report["rows"]] != cases
    ):
        raise ValueError("Unexpected report")
    for row in report["rows"]:
        case = row["case"]
        if case in _STOPS:
            # Stops must still match the fixed local scripts. Never call the live retriever.
            if row != prepare(case, language, _no_search):
                raise ValueError("Changed control")
            continue
        key = _GUIDES[case]
        step = locked_step(key, language)
        if (
            row.keys()
            != {
                "case",
                "language",
                "synthetic_only",
                "human_review_required",
                "route",
                "reason",
                "baseline",
                "draft",
                "source",
                "qwen_status",
                "model_ms",
                "model",
            }
            or row["synthetic_only"] is not True
            or row["human_review_required"] is not True
            or row["language"] != language
            or row["model"] != ollama.MODEL
            or row["reason"] != "matched_demo_rule"
            or type(row["model_ms"]) is not int
            or row["model_ms"] < 0
            or row["baseline"] != f"{GREETING[language][0]} {step}"
            or row["draft"] not in [p.replace("[STEP]", step) for p in _patterns(key, language)]
            or not _matches(row)
        ):
            raise ValueError("Changed training reply")


def _no_search(_query: str) -> dict:
    raise ValueError("A control unexpectedly requested retrieval")


def reopen(language: Language, root: Path, *, reuse: bool = False) -> int:
    """Leave the original JSON and HTML intact, including a dashboard open in another tab."""
    from .qwen_report import comparison

    path = root / f"{_stem(language, reuse)}.json"
    if not path.is_file():
        mode = " --reuse" if reuse else ""
        raise ValueError(
            f"Missing {path.name}. Run 'lab evaluate-qwen --language {language}{mode}' first."
        )
    with path.open("rb") as source:
        raw = source.read(65537)
    try:
        if len(raw) > 65536:
            raise ValueError("Unexpected size")
        report = json.loads(raw.decode("utf-8"))
        _validate_saved(report, language)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError(
            "Unexpected saved comparison. Check the language and training version."
        ) from None
    suffix = f"reuse-{language}" if reuse else language
    output = root / f"qwen-feedback-{suffix}.html"
    write_atomic(output, comparison(report))
    print(f"Open data/local/lab/{output.name}. Earlier browser votes are not in the saved run.")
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
