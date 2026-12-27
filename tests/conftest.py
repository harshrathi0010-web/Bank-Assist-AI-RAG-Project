"""Local-only synthetic evidence for intake and safety tests."""

import pytest

from bankassist.layouts import SectionText
from bankassist.passages import Passage
from bankassist.policy.evidence import fingerprint
from bankassist.policy.lookup import REQUESTS, EvidenceMatch


@pytest.fixture
def candidate():
    def build(intent, *, checked_only=False):
        spec = REQUESTS[intent]
        row = spec.source == "S1"
        passage = Passage(
            id=f"{spec.source}:{'a' * 64}:{spec.locator}",
            source_id=spec.source,
            publisher="RBI",
            title="Fictional test PDF",
            edition="Test edition",
            sha256="a" * 64,
            url="https://example.invalid/test.pdf",
            scope_note="Fictional support training",
            review_status="candidate",
            section=SectionText(
                spec.locator,
                (spec.topic,),
                (4,),
                "Example",
                f"Test evidence for {intent}",
                "Shared conditions" if row else "",
                (3,) if row else (),
            ),
        )
        return EvidenceMatch(
            passage, "c" * 64, fingerprint(passage), "checked" if checked_only else "unchecked", 1
        )

    return build
