"""Local two-reviewer workflow. Preserve initial votes, never output complaint wording."""

import json
import unicodedata
from pathlib import Path

from .evidence import digest
from .suite import (
    HEADER,
    TOPICS,
    Suite,
    canonical,
    development_prompts,
    diagnostic_rows,
    first_turn_rows,
    load_suite,
    parse,
    probe_rows,
    public_inputs,
    read_sheet,
    records,
)

REASONS = {"source", "intent", "route", "translation"}
IDS = tuple(f"{prefix}{n:02}" for prefix in TOPICS for n in range(1, 51))


def create_kit(root: Path):
    path = root / "review" / "blank.psv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8-sig", newline="\n") as file:
        file.write(HEADER + "\n")
        for key in IDS:
            file.write(key + "||||\n")
    print("Blank sheet created at data/local/review/blank.psv. Use fictional cases only.")


def votes(path, profiles):
    sheet = {}
    for key, label, prompts in records(read_sheet(path)):
        if label not in profiles or TOPICS[key[0]] not in profiles[label]["topics"]:
            raise ValueError(f"Invalid reviewer profile at {key}")
        if any(unicodedata.category(c) == "Cc" for q in prompts for c in q):
            raise ValueError(f"Control character in {key}")
        sheet[key] = (label, prompts)
    if sheet.keys() != set(IDS):
        raise ValueError("Each reviewer must label the same 250 cases")
    return sheet


def resolutions(path, disputes, profiles):
    if path is None:
        if disputes:
            raise ValueError(
                "Resolve all disputed labels first. IDs " + ", ".join(sorted(disputes))
            )
        return {}
    lines = read_sheet(path).splitlines()
    if not disputes or not lines or lines[0] != "id|profile|reason":
        raise ValueError("Supply id|profile|reason only when labels disagree")
    answers = {}
    for i, line in enumerate(lines[1:], 2):
        fields = line.split("|")
        if len(fields) != 3:
            raise ValueError(f"Invalid adjudication on line {i}")
        key, label, reason = fields
        if (
            key not in disputes
            or key in answers
            or reason not in REASONS
            or label not in profiles
            or TOPICS[key[0]] not in profiles[label]["topics"]
        ):
            raise ValueError(f"Invalid adjudication on line {i}")
        answers[key] = (label, reason)
    if answers.keys() != disputes:
        raise ValueError("Every disputed label needs a resolution")
    return answers


def check_novelty(key, prompts, known):
    """Catch simple public copies with an added prefix or suffix word."""
    for text in prompts:
        parts = text.split()
        if len(parts) > 1:
            variants = (text.split(maxsplit=1)[1], text.rsplit(maxsplit=1)[0])
            if any(canonical(v) in known for v in variants):
                raise ValueError(f"Possible reuse of public wording at {key}")


def reviewed(paths, resolve=None):
    """Match rows by ID. The two original label sets need not meet the final quotas."""
    if len(paths) != 2 or paths[0].samefile(paths[1]):
        raise ValueError("Supply two different reviewer files")
    public = load_suite()
    _, labels, controls, _ = public_inputs()
    profiles = json.loads(labels)
    left, right = (votes(file, profiles) for file in paths)
    known = development_prompts() | {
        canonical(q) for c in (*public.cases, *public.controls) for q in c.prompts
    }
    known.update(canonical(q) for row in first_turn_rows() for q in row[2:])
    known.update(canonical(q) for row in diagnostic_rows() + probe_rows() for q in row[3:])
    disputes = set()
    for key in IDS:
        a, questions = left[key]
        b, other = right[key]
        if questions != other:
            raise ValueError(f"Reviewers received different wording at {key}")
        check_novelty(key, questions, known)
        if a != b:
            disputes.add(key)
    rulings = resolutions(resolve, disputes, profiles)
    lines = [HEADER]
    for key in IDS:
        label, questions = left[key]
        if key in rulings:
            label = rulings[key][0]
        lines.append("|".join([key, label, *questions]))
    raw = "\n".join(lines) + "\n"
    cases = parse(raw, profiles, known)
    suite = Suite(digest([raw, labels, controls]), cases, public.controls, True)
    # Only controlled codes and fingerprints leave this function alongside the suite.
    agreement = {
        "cases": len(IDS),
        "initial_agreements": len(IDS) - len(disputes),
        "disputed": sorted(disputes),
        "resolution_reasons": {k: v[1] for k, v in rulings.items()},
        "review_revision": digest([left, right, rulings]),
    }
    return suite, agreement
