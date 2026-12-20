import hashlib
import io
import json

import pytest
from pypdf import PdfWriter

from bankassist import collection
from bankassist.catalog import read_catalog
from bankassist.preview import page_matches


@pytest.fixture
def snapshot():
    raw = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=90, height=120)
    writer.write(raw)
    content = raw.getvalue()
    src = read_catalog()[0].model_copy(
        update={
            "pages": 1,
            "sha256": hashlib.sha256(content).hexdigest(),
        }
    )
    return src, content


def test_cache_and_revision_protection(snapshot, tmp_path, monkeypatch):
    src, data = snapshot
    monkeypatch.setattr(collection, "download", lambda _: data)
    result = collection.collect((src,), tmp_path)
    assert result["verified"] == 1
    assert result["sources"][0]["needs_ocr"] == [1]
    folder = tmp_path / src.id / src.sha256
    record = json.loads((folder / "pages-native.jsonl").read_text(encoding="utf-8"))
    assert record["page"] == 1 and record["source_id"] == src.id
    monkeypatch.setattr(collection, "download", lambda _: pytest.fail("Unexpected network request"))
    assert collection.collect((src,), tmp_path)["sources"][0]["cached"]
    assert collection.collect((src,), tmp_path, offline=True)["verified"] == 1
    monkeypatch.setattr(collection, "download", lambda _: data + b"modified")
    assert collection.collect((src,), tmp_path, refresh=True)["failed"] == 1
    assert (folder / "original.pdf").read_bytes() == data
    (folder / "original.pdf").write_bytes(data + b"changed on disk")
    assert collection.collect((src,), tmp_path, offline=True)["failed"] == 1


def test_link_only_records_are_not_fetched(snapshot, tmp_path, monkeypatch):
    src, _ = snapshot
    ref = src.model_copy(update={"sha256": None, "pages": None})
    monkeypatch.setattr(collection, "download", lambda _: pytest.fail("Unexpected network request"))
    assert collection.collect((ref,), tmp_path)["references"] == 1
    assert collection.collect((src,), tmp_path, offline=True)["failed"] == 1


def test_ocr_keeps_native_rows_and_flags_text(snapshot, tmp_path, monkeypatch):
    src, data = snapshot
    monkeypatch.setattr(collection, "download", lambda _: data)
    monkeypatch.setattr(collection, "ocr_page", lambda *_: "ATM  cash\n not dispensed")
    collection.collect((src,), tmp_path)
    result = collection.collect((src,), tmp_path, offline=True, ocr=True)
    assert result["sources"][0]["ocr_unreviewed"] == [1]
    assert not list(page_matches((src,), "cash", tmp_path))
    hits = list(page_matches((src,), "CASH NOT", tmp_path, ocr=True))
    assert hits[0]["method"] == "ocr_unreviewed"
    assert hits[0]["page"] == 1
    assert hits[0]["id"] == src.id


def test_partial_failure_is_visible(snapshot, tmp_path, monkeypatch):
    src, data = snapshot
    bad = src.model_copy(update={"id": "S22"})
    monkeypatch.setattr(collection, "download", lambda s: data if s == src else b"<html>error")
    result = collection.collect((bad, src), tmp_path)
    assert (result["failed"], result["verified"]) == (1, 1)
    assert not (tmp_path / bad.id).exists()
    assert json.loads((tmp_path / "last-run.json").read_text(encoding="utf-8")) == result


def test_size_and_page_count(snapshot, monkeypatch):
    src, data = snapshot
    with pytest.raises(ValueError, match="page count"):
        collection.extract(src.model_copy(update={"pages": 2}), data)
    monkeypatch.setattr(collection, "MAX_BYTES", 8)
    with pytest.raises(ValueError, match="exceeds"):
        collection.verify(src, data)
