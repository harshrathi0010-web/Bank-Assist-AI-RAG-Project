import json
from typing import get_args

import pytest
from pydantic import ValidationError

from bankassist.catalog import Source, Topic, read_catalog


def test_pilot_coverage():
    sources = read_catalog()
    assert set(get_args(Topic)) == {t for s in sources if s.sha256 for t in s.topics}
    assert all(s.review_status == "candidate" for s in sources)


@pytest.mark.parametrize(
    "change",
    [
        {"id": "../S1"},
        {"url": "http://rbi.org.in/foo.pdf"},
        {"url": "https://rbi.org.in.example.com/f.pdf"},
        {"url": "https://www.npci.org.in/doc.pdf"},
        {"review_status": "approved"},
        {"sha256": None},
        {"sections": []},
        {"topics": ["upi", "upi"]},
    ],
)
def test_invalid_source(change):
    data = read_catalog()[0].model_dump()
    with pytest.raises(ValidationError):
        Source.model_validate(data | change)


def test_duplicate_source(tmp_path):
    item = read_catalog()[0].model_dump()
    path = tmp_path / "sources.json"
    path.write_text(json.dumps([item, item]), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        read_catalog(path)
