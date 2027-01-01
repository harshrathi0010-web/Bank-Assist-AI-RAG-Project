"""Isolated training inputs. No account, complaint or review database is opened."""

import json
from dataclasses import replace

from ..catalog import ROOT
from ..layouts import SectionText
from ..passages import Passage
from ..platform import evidence_draft as draft
from ..platform import evidence_preview as preview
from ..platform.source_registry import Evidence, Library
from .suite import LANGS

BASELINE = ROOT / "evaluation" / "phase6e4" / "wording.json"
# Expected sources and excerpts are independent of the production intent map.
ROWS = {
    "atm": ("S1:1(a)", "Customer’s account debited but cash not dispensed."),
    "person": (
        "S1:4(a)",
        "Account debited but the beneficiary account is not credited (transfer of funds).",
    ),
    "merchant": (
        "S1:4(b)",
        "Account debited but transaction confirmation not received at merchant location (payment to merchant).",
    ),
}
DOMESTIC = "both the originator and beneficiary are within India"
FACTS = dict(urgent=False, authorised="yes", debit="yes", domestic=1, incident="2026-12-20")
BANK = "training-a"


def baseline():
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    keys = {f"{issue}/{lang}" for issue in ROWS for lang in LANGS}
    if not isinstance(data, dict) or set(data) != keys:
        raise ValueError("Missing or unexpected draft baseline case.")
    for pair in data.values():
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or pair[0] == pair[1]
            or any(
                not isinstance(t, str) or t.count("?") != 1 or not t.endswith("?") or "[STEP]" in t
                for t in pair
            )
        ):
            raise ValueError("Invalid draft baseline pair.")
    return data


def fixtures():
    items = {}
    for issue, (key, finding) in ROWS.items():
        topic = "atm" if issue == "atm" else "upi"
        locator = key.split(":")[1]
        p = Passage(
            id=f"S1:{'0' * 64}:{locator}",
            source_id="S1",
            sha256="0" * 64,
            publisher="RBI",
            title="Fictional test extract",
            edition="fixture-v1",
            url="https://example.invalid/fixture",
            scope_note="Offline test only",
            review_status="candidate",
            section=SectionText(
                locator,
                (topic,),
                (4,),
                topic.upper(),
                finding + " Fictional reversal example.",
                f"Test scope where {DOMESTIC}.",
                (3,),
            ),
        )
        items[key] = Evidence(p, "unchecked")
    return items


def sources(pdf, library=None):
    if not pdf:
        return fixtures()
    items, _ = (library or Library()).scan()
    # No silent substitution of fixtures for missing or withdrawn extractions.
    selected = {}
    for key, _ in ROWS.values():
        if key not in items or items[key].extraction == "withdrawn":
            raise ValueError(
                f"Check the verified local extraction and withdrawal status for {key}."
            )
        selected[key] = items[key]
    return selected


def revisions(items):
    return {key: item.revision for key, item in items.items()}


def decisions(items):
    # Simulate scoped decisions in memory. Never create real approvals.
    return {
        key: dict(
            state="approved",
            revision=revision,
            version=1,
            seq=2,
            bank=BANK,
            valid_from="2026-01-01",
            valid_to="2026-12-21",
            review_until="9999-12-31",
        )
        for key, revision in revisions(items).items()
    }


def prepare(search, facts, language, items, events, bank=BANK):
    """Replay the ticket-to-context stages using the same selectors as the portal."""
    spec = preview.request_for(facts)
    if spec is None or not bank:
        return "no_confirmed_scope", None, None
    pool, reason = preview.select_pool(items, spec, bank, facts["incident"], events.get)
    if reason != "eligible":
        return reason, None, None
    ranks = preview.retrieve(search, spec, pool)
    if not ranks:
        return "no_match", None, None
    key = f"{spec.source}:{spec.locator}"
    context = draft.build(spec, language, pool[key].evidence)
    if context is None:
        return "unsupported_context", None, None
    return key, context, ranks


def controls(search):
    """A control passes only at its intended stop, before any wording selection."""
    items = fixtures()
    events = decisions(items)
    facts = dict(FACTS, issue="atm")
    key = ROWS["atm"][0]
    out = []

    def check(name, expected, **changes):
        args = dict(facts=facts, language="en", items=items, events=events)
        actual, context, _ = prepare(search, **(args | changes))
        out.append(
            dict(
                case=name,
                expected=expected,
                actual=actual,
                ok=actual == expected and context is None,
            )
        )

    for name, patch in (
        ("Urgent", {"urgent": True}),
        ("Unauthorised", {"authorised": "no"}),
        ("Unknown debit", {"debit": "unknown"}),
        ("International", {"domestic": 0}),
        ("Missing date", {"incident": None}),
        ("Beyond training date", {"incident": "2026-12-22"}),
        ("Unsupported issue", {"issue": "card"}),
    ):
        check(name, "no_confirmed_scope", facts=facts | patch)
    check("Missing bank", "no_confirmed_scope", bank=None)
    check("Other bank", "different_bank", bank="training-b")
    check(
        "Only neighbouring rows", "unavailable", items={k: v for k, v in items.items() if k != key}
    )
    check("No decision", "candidate", events={})
    for name, expected, patch in (
        ("Pending", "pending", dict(state="pending")),
        ("Retired", "retired", dict(state="retired")),
        ("Changed revision", "changed", dict(revision="1" * 64)),
        ("Expired review", "expired", dict(review_until="2000-01-01")),
        ("Outside incident window", "outside_window", dict(valid_to="2026-12-19")),
    ):
        check(name, expected, events={key: events[key] | patch})
    check("Withdrawn", "withdrawn", items={key: replace(items[key], extraction="withdrawn")})
    p = items[key].passage
    for name, patch in (
        ("Missing shared terms", dict(context="", context_pages=())),
        ("Oversized extract", dict(context=DOMESTIC + "x" * 4096)),
        ("Wrong page", dict(pages=(5,))),
    ):
        altered = p.model_copy(update={"section": replace(p.section, **patch)})
        damaged = {key: replace(items[key], passage=altered)}
        check(name, "unsupported_context", items=damaged, events=decisions(damaged))
    return out
