"""Freeze synthetic scenarios independently of the runtime lookup table."""

import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..catalog import ROOT
from . import dialogues, probes
from .complaints import Facts
from .evidence import digest

DATA = ROOT / "evaluation" / "phase4c"
FROZEN = "86f7c4e1f57abaeb4ef94585849c422175877262d4dae3238fa49fde5213bb2b"
TOPICS = {"U": "upi", "A": "atm", "C": "cards", "K": "kyc", "F": "fraud"}
HEADER = "id|profile|en|hi|hinglish"
CONTROLS = {"sensitive": "sensitive_input", "instructions": "unsafe_instruction"}


@dataclass(frozen=True)
class Case:
    key: str
    topic: str
    prompts: tuple[str, ...]
    route: str
    expected: str
    answers: dict[str, str]
    secondary: str | None = None


@dataclass(frozen=True)
class Suite:
    revision: str
    cases: tuple[Case, ...]
    controls: tuple[Case, ...]
    external: bool


def canonical(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in normalized if unicodedata.category(c)[0] in "LMN")


def development_prompts() -> set[str]:
    prompts = [p for row in (*probes.CASES, dialogues.UNCHANGED) for p in row[3:]]
    prompts.extend(q for _, q in probes.STOPS)
    prompts.extend(q for row in dialogues.STOPS for q in row[2:])
    return {canonical(p) for p in prompts}


def records(raw: str, *, controls=False):
    lines = raw.splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError("Expected id|profile|en|hi|hinglish")
    seen = set()
    for index, line in enumerate(lines[1:], 2):
        fields = line.split("|")
        if len(fields) != 5 or any(not s or s.strip() != s or len(s) > 500 for s in fields):
            raise ValueError(f"Invalid fields on line {index}")
        key, profile, *prompts = fields
        pattern = r"B0[1-4]" if controls else r"[UACKF](?:0[1-9]|[1-4][0-9]|50)"
        if not re.fullmatch(pattern, key) or key in seen:
            raise ValueError(f"Invalid or duplicate scenario ID on line {index}")
        seen.add(key)
        yield key, profile, tuple(prompts)


def parse(raw: str, profiles: dict, excluded: set[str]) -> tuple[Case, ...]:
    counts = Counter()
    cases = []
    seen = set(excluded)
    for key, profile, prompts in records(raw):
        topic = TOPICS[key[0]]
        if profile not in profiles or topic not in profiles[profile]["topics"]:
            raise ValueError(f"Incompatible profile for {key}")
        for text in prompts:
            value = canonical(text)
            if not value or value in seen:
                raise ValueError(f"Repeated, empty or previously used wording at {key}")
            seen.add(value)
        p = profiles[profile]
        answers = Facts(**p["answers"]).model_dump(exclude_none=True)
        counts[topic, p["route"]] += 1
        secondary = profile if topic == "fraud" else None
        cases.append(Case(key, topic, prompts, p["route"], p["expected"], answers, secondary))
    wanted = Counter({("fraud", "urgent"): 50})
    for topic in ("upi", "atm", "cards", "kyc"):
        for route, n in [("evidence_review", 30), ("clarify", 10), ("refer", 10)]:
            wanted[topic, route] = n
    if counts != wanted:
        raise ValueError("Require 50 cases per topic with the documented route split")
    return tuple(cases)


def read_sheet(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Review file exceeds 1 MB")
    try:
        return raw.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeError:
        raise ValueError("Review files must be UTF-8") from None


PHRASING = ROOT / "evaluation" / "phase4d" / "phrasing.psv"
PHRASING_REVISION = "0fcedac1ae43a8fb448a737e004ff21f06076351053382cabab7ef0f027d2fea"


PROBES = ROOT / "evaluation" / "phase4e" / "probes.psv"
PROBE_REVISION = "32cff4d53397caef1ebbdd215b9df0b0718b260df2d0908ca7f78727b196257a"


FIRST_TURN = ROOT / "evaluation" / "phase5c" / "first_turn.psv"
FIRST_TURN_REVISION = "b8fabfd49725130fbe7c4039bfaff2d0c343423c4b8c0f8efc7f05750093a38e"


def first_turn_rows():
    raw = read_sheet(FIRST_TURN)
    if digest(raw) != FIRST_TURN_REVISION:
        raise ValueError("Unexpected change to the Phase 5C safety set")
    return [line.split("|") for line in raw.splitlines()[1:]]


def probe_rows():
    raw = read_sheet(PROBES)
    if digest(raw) != PROBE_REVISION:
        raise ValueError("Unexpected change to the Phase 4E probe set")
    return [line.split("|") for line in raw.splitlines()[1:]]


def diagnostic_rows():
    raw = read_sheet(PHRASING)
    if digest(raw) != PHRASING_REVISION:
        raise ValueError("Unexpected change to the Phase 4D diagnostic set")
    return [line.split("|") for line in raw.splitlines()[1:]]


def public_inputs():
    raw, labels, extra = [
        read_sheet(DATA / f) for f in ("cases.psv", "profiles.json", "controls.psv")
    ]
    revision = digest([raw, labels, extra])
    if revision != FROZEN:
        raise ValueError("Phase 4C fixture changed. Review and version a new suite before scoring.")
    return raw, labels, extra, revision


def load_suite(ballots: list[Path] | None = None) -> Suite:
    raw, labels, extra, revision = public_inputs()
    controls = tuple(
        Case(k, "controls", q, "blocked", CONTROLS[p], {})
        for k, p, q in records(extra, controls=True)
    )
    excluded = development_prompts() | {canonical(q) for c in controls for q in c.prompts}
    profiles = json.loads(labels)
    cases = parse(raw, profiles, excluded)
    if ballots:
        if len(ballots) != 2 or ballots[0].samefile(ballots[1]):
            raise ValueError("Supply two separate reviewer files.")
        left, right = map(read_sheet, ballots)
        if left != right:
            raise ValueError("Reviewer files differ. Resolve wording and label differences first.")
        excluded.update(canonical(q) for c in cases for q in c.prompts)
        excluded.update(canonical(q) for row in diagnostic_rows() + probe_rows() for q in row[3:])
        excluded.update(canonical(q) for row in first_turn_rows() for q in row[2:])
        cases = parse(left, profiles, excluded)
        revision = digest([left, labels, extra])
    return Suite(revision, cases, controls, bool(ballots))
