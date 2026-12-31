"""Keep the approved PDF candidate set distinct from customer guidance."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bankassist.platform import evidence_preview as preview
from bankassist.platform.source_registry import Evidence

FACTS = dict(incident="2026-12-20", urgent=0, domestic=1, authorised="yes", debit="yes")


@pytest.mark.parametrize(
    "change",
    [
        {"urgent": 1},
        {"authorised": "unknown"},
        {"authorised": "no"},
        {"debit": "no"},
        {"domestic": 0},
        {"incident": None},
        {"incident": "2026-12-22"},
        {"incident": "yesterday"},
        {"issue": "card"},
        {"issue": "kyc"},
        {"issue": "partial"},
        {"issue": "pending"},
    ],
)
def test_unsupported_or_unconfirmed_cases_stop(change):
    assert preview.request_for({**FACTS, "issue": "atm", **change}) is None


def example(candidate, intent):
    p = candidate(intent).passage
    spec = preview.REQUESTS[intent]
    passage = p.model_copy(update={"section": replace(p.section, text=spec.query)})
    return f"{p.source_id}:{p.section.locator}", Evidence(passage, "checked")


@pytest.mark.parametrize(
    "issue,intent", [("person", "upi-person"), ("merchant", "upi-merchant"), ("atm", "failure")]
)
def test_channels_filtered_before_vector_search(monkeypatch, candidate, issue, intent):
    spec = preview.request_for({**FACTS, "issue": issue})
    items = dict(example(candidate, k) for k in ("upi-person", "upi-merchant", "failure", "timing"))
    key, expected = example(candidate, intent)
    assert spec == preview.REQUESTS[intent]

    def latest(db, item):
        return dict(
            version=2,
            seq=4,
            bank="training-a",
            valid_from="2026-01-01",
            valid_to="2026-12-21",
            review_until="9999-12-31",
            state="retired" if item == "S9:Q20" else "approved",
            revision=items[item].revision,
        )

    monkeypatch.setattr(preview, "latest", latest)
    pool, state = preview.eligible_pool(None, items, spec, "training-a", "2026-12-20")
    assert state == "eligible" and list(pool) == [key]
    assert pool[key].evidence == expected

    def vectors(query, texts):
        assert query == spec.query
        assert len(texts) == 1 and texts[0].endswith(spec.query)
        return [1.0, 0.0], [[1.0, 0.0]]

    for mode in ("lite", "e5"):
        result = preview.retrieve(SimpleNamespace(mode=mode, review_vectors=vectors), spec, pool)
        assert result["eligible"] == result["keyword_rank"] == result["vector_rank"] == 1


def test_no_substitution_when_ranking_disagrees(candidate, monkeypatch):
    key, entry = example(candidate, "failure")
    pool = {key: preview.Approved(entry, 1, 2, "2026-01-01", "2026-12-21", "9999-12-31")}
    spec = preview.REQUESTS["failure"]
    correct = entry.passage.id
    for order, lexical, vector in [
        ([], [], []),
        (["other", correct], [correct], [correct]),
        ([correct], [], [correct]),
        ([correct], [correct], []),
    ]:
        result = dict(order=order, lexical=lexical, vector=vector)
        monkeypatch.setattr(preview, "rank", lambda *args, result=result, **kwargs: result)
        assert preview.retrieve(None, spec, pool) is None
