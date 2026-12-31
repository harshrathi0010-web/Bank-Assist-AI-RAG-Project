"""Offline evidence gates, separate from the account lifecycle tests."""

import hashlib
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bankassist.catalog import read_catalog
from bankassist.platform import create_app
from bankassist.platform import source_registry as registry
from bankassist.policy.evidence import record


def test_demo_has_no_source_management_routes(tmp_path):
    app = create_app(tmp_path / "demo.sqlite3")
    assert all(not route.path.startswith("/v1/source-reviews") for route in app.routes)


def test_pdf_bytes_must_match_registered_snapshot(tmp_path, monkeypatch):
    raw = b"%PDF-1.7\nlocal binary fixture"
    checksum = hashlib.sha256(raw).hexdigest()
    fixture = read_catalog()[0].model_copy(update={"sha256": checksum})
    monkeypatch.setattr(registry, "read_catalog", lambda: (fixture,))
    library = registry.Library(tmp_path)
    path = tmp_path / fixture.id / checksum / "original.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    assert library.pdf(checksum) == raw
    path.write_bytes(raw + b"changed")
    for digest in (checksum, "f" * 64):
        with pytest.raises(HTTPException) as exc:
            library.pdf(digest)
        assert exc.value.status_code == 404 and str(tmp_path) not in exc.value.detail


def test_broken_review_file_prevents_selection_and_clears_visible_results(
    tmp_path, monkeypatch, candidate
):
    passage = candidate("failure").passage
    corpus = SimpleNamespace(
        passages=[passage], skipped={"S2": "Reference only"}, rejected={"S10": str(tmp_path)}
    )
    monkeypatch.setattr(registry, "read_corpus", lambda *_: corpus)
    library = registry.Library(tmp_path)
    items, issues = library.scan()
    item = items["S1:1(a)"]
    assert "S2" in issues and "S10" in issues and str(tmp_path) not in str(issues)
    assert item.describe()["extraction"] == "unchecked"
    assert registry.status(item, None, registry.today()) == "candidate"
    for state in ("checked", "withdrawn"):
        record(tmp_path / "policy", passage, item.revision, state)
        updated, _ = library.scan()
        expected = "candidate" if state == "checked" else "withdrawn"
        assert registry.status(updated["S1:1(a)"], None, registry.today()) == expected
    (tmp_path / "policy" / "reviews.json").write_bytes(b"not json")
    items, issues = library.scan()
    assert not items and "Library" in issues


def test_context_is_part_of_the_revision(candidate):
    p = candidate("failure").passage
    changed = replace(p.section, context="Different common condition")
    original = registry.Evidence(p, "checked")
    assert (
        original.revision
        != registry.Evidence(p.model_copy(update={"section": changed}), "checked").revision
    )
    assert registry.usable(p)
    for section in [
        replace(p.section, pages=()),
        replace(p.section, context=""),
        replace(p.section, context="", context_pages=()),
        replace(p.section, pages=(0,)),
        replace(p.section, text=" "),
    ]:
        assert not registry.usable(p.model_copy(update={"section": section}))


def test_empty_local_collection_is_not_a_server_error(tmp_path):
    items, issues = registry.Library(tmp_path).scan()
    assert not items
    assert issues["S1"] == "Not collected locally" and issues["S2"] == "Reference only"
