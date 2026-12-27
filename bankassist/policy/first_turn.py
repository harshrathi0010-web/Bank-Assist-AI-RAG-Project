"""First-contact regression checks. No PDFs, models or free text in the output."""

from ..desk.templates import URGENT
from ..lab.draft import SAFETY_SOURCE
from .complaints import Complaint, assess
from .questions import LANGUAGES
from .retrieval import screen
from .suite import first_turn_rows


def evaluate() -> dict:
    failures = []
    count = urgent = urgent_passed = 0
    lookups = []

    def unexpected(*args, **kwargs):
        lookups.append(True)
        return None

    for key, expected, *versions in first_turn_rows():
        for language, text in zip(LANGUAGES, versions, strict=True):
            lookups.clear()
            result = assess(Complaint(text=text, language=language), unexpected)
            passed = (
                result["route"] == expected
                and not lookups
                and result["draft"] is None
                and result["citation"] is None
                and result.get("review") is None
            )
            if expected == "urgent":
                urgent += 1
                passed = (
                    passed
                    and screen(text) == "urgent_review"
                    and result.get("safety") == URGENT[language]
                    and result.get("source") == SAFETY_SOURCE
                    and result["question"] is None
                )
                urgent_passed += int(passed)
            elif screen(text) == "urgent_review":
                passed = False
            count += 1
            if not passed:
                failures.append(
                    {
                        "case": key,
                        "language": language,
                        "expected": expected,
                        "route": result["route"],
                        "lookup": bool(lookups),
                    }
                )
    return {
        "count": count,
        "passed": count - len(failures),
        "urgent": urgent,
        "urgent_passed": urgent_passed,
        "failures": failures,
    }
