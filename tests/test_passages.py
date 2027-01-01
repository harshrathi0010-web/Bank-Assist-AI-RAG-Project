"""Offline, invented layout fixtures. Test values carry no policy meaning."""

import hashlib
import json

import pytest

from bankassist import layouts, passages, research
from bankassist.__main__ import main
from bankassist.catalog import read_catalog
from bankassist.collection import json_bytes
from bankassist.passages import INDEX, load_passages, prepare

INTRO = "General Instructions covering the TAT : 1. Demo only. 7. Domestic transactions."
TABLE = """Header to remove
1 Automated Teller Machines
a Cash not dispensed T + 8 ₹ 11
2 Card Transaction
a Card to card transfer T + 8 ₹ 12
b Point of sale
Auto-reversal T + 9 ₹ 13
c Online checkout
3 Immediate Payment System
a Ignored in this project
4 Unified Payments Interface
a Transfer to beneficiary
not credited T + 8 ₹ 14
b No confirmation at merchant T + 9 ₹ 15"""


def test_rows_and_shared_cells():
    rows = layouts.payment_rows({3: INTRO, 4: TABLE})
    cells = {r.locator: r.text for r in rows}
    assert list(cells) == ["1(a)", "2(a)", "2(b)", "2(c)", "4(a)", "4(b)"]
    assert cells["2(c)"] == "Online checkout Auto-reversal T + 9 ₹ 13"
    assert cells["2(b)"].endswith("Auto-reversal T + 9 ₹ 13")
    assert "not credited T + 8 ₹ 14" in cells["4(a)"]
    assert "merchant" not in cells["4(a)"]
    assert "beneficiary" not in cells["4(b)"]
    assert all(row.context_pages == (3,) and "Domestic" in row.context for row in rows)
    assert all(row.pages == (4,) and "Header" not in row.text for row in rows)


@pytest.mark.parametrize("missing", ["b No confirmation", "₹ 14", "Auto-reversal", "beneficiary"])
def test_unclear_table_stops_extraction(missing):
    with pytest.raises(ValueError):
        layouts.payment_rows({3: INTRO, 4: TABLE.replace(missing, "")})


def test_faq_across_pages_and_missing_next_question():
    pages = {
        6: "6\nQ 24. First?\nAns. Start of",
        7: "7\nanswer, not the next one.\nQ 25. Skip?\nAns. Yes.",
        8: "8\nQ 26. Second?\nAns. Finished.\nQ 27. Next?",
    }
    first, second = layouts.kyc_faq(pages)
    assert first.pages == (6, 7)
    assert first.text == "Start of answer, not the next one."
    assert second.pages == (8,) and second.text == "Finished."
    pages[8] = pages[8].split("Q 27")[0]
    with pytest.raises(ValueError, match="boundary"):
        layouts.kyc_faq(pages)


def test_atm_questions_and_unwanted_footer():
    sample = "\n".join(f"{n}. Which?\nAns. Item {n}" for n in range(18, 24))
    faq = layouts.atm_faq({3: sample})
    assert [row.text for row in faq] == [f"Item {n}" for n in range(18, 23)]
    sample = "RBI cautions against frauds in the name of KYC updation\nDo’s X Don’ts Y (Demo) Press Release: Z"
    assert layouts.advisory({1: sample})[0].text == "Do’s X Don’ts Y"
    with pytest.raises(ValueError):
        layouts.advisory({1: sample.replace("Don’ts", "")})


@pytest.fixture
def local(tmp_path, monkeypatch):
    # Substitute only the PDF decoder. The digest, catalog, file IO and JSONL checks are real.
    raw = b"%PDF-fixture"
    digest = hashlib.sha256(raw).hexdigest()
    catalog = list(read_catalog())
    catalog[0] = catalog[0].model_copy(update={"sha256": digest})
    folder = tmp_path / "S1" / digest
    folder.mkdir(parents=True)
    (folder / "original.pdf").write_bytes(raw)
    records = [
        {"page": i, "method": "embedded", "text": t}
        for i, t in enumerate(("Cover", "Cover", INTRO, TABLE, "Other"), start=1)
    ]
    (folder / "pages-native.jsonl").write_bytes(b"".join(map(json_bytes, records)))
    monkeypatch.setitem(layouts.LAYOUTS, "S1", (digest, (3, 4), layouts.payment_rows))
    monkeypatch.setattr(passages, "extract", lambda source, pdf: records)
    monkeypatch.setattr(research, "STORE", tmp_path)
    monkeypatch.setattr(research, "read_catalog", lambda: tuple(catalog))
    return tuple(catalog), folder, records


def test_prepare_is_repeatable_and_preserves_originals(local, tmp_path):
    sources, folder, _ = local
    before = {file: file.read_bytes() for file in folder.iterdir()}
    first = prepare(sources, tmp_path)
    snapshot = (tmp_path / INDEX).read_bytes()
    second = prepare(sources, tmp_path)
    assert first == second and (tmp_path / INDEX).read_bytes() == snapshot
    assert before == {file: file.read_bytes() for file in folder.iterdir()}
    assert not first.rejected
    assert set(first.skipped) == {s.id for s in sources if s.id != "S1"}
    rows = load_passages(sources, tmp_path)
    assert len({r.id for r in rows}) == 6
    assert all(r.review_status == "candidate" and r.bank is None for r in rows)
    assert rows[0].sha256 == sources[0].sha256
    with pytest.raises(ValueError, match="stale"):
        load_passages(sources[:-1], tmp_path)


@pytest.mark.parametrize("filename", ["original.pdf", "pages-native.jsonl", INDEX])
def test_modified_inputs_or_snapshot_are_rejected(local, tmp_path, filename):
    sources, folder, _ = local
    prepare(sources, tmp_path)
    path = (tmp_path if filename == INDEX else folder) / filename
    new = path.read_bytes().replace(b"merchant", b"other") if filename == INDEX else b"corrupt"
    path.write_bytes(new)
    with pytest.raises(ValueError, match="prepare"):
        load_passages(sources, tmp_path)
    if filename != INDEX:
        result = prepare(sources, tmp_path)
        assert "S1" in result.rejected and not result.passages
        with pytest.raises(ValueError, match="empty"):
            load_passages(sources, tmp_path)


@pytest.mark.parametrize("method", ["needs_ocr", "ocr_unreviewed"])
def test_unreviewed_pages_excluded(local, tmp_path, method):
    sources, folder, records = local
    records[3]["method"] = method
    (folder / "pages-native.jsonl").write_bytes(b"".join(map(json_bytes, records)))
    result = prepare(sources, tmp_path)
    assert not result.passages and "scan" in result.rejected["S1"]


def test_cli_round_trip(local, tmp_path, capsys):
    assert main(["search", "upi transfer"]) == 1
    assert "prepare" in capsys.readouterr().err
    assert main(["prepare"]) == 0
    assert json.loads(capsys.readouterr().out)["passages"] == 6
    assert main(["search", "shop confirmation", "--topic", "upi", "--limit", "1"]) == 0
    (hit,) = json.loads(capsys.readouterr().out)["hits"]
    assert hit["locator"] == "4(b)" and hit["url"].endswith("#page=4")
    assert hit["review_status"] == "candidate" and hit["context_pages"] == [3]
    assert main(["benchmark"]) == 1
    assert "needs" in capsys.readouterr().err
    assert not (tmp_path / "benchmark.json").exists()


def test_review_is_local_and_escapes_text(local, tmp_path, monkeypatch):
    from bankassist import review

    sources, folder, records = local
    records[3]["text"] += " <script>example</script>"
    (folder / "pages-native.jsonl").write_bytes(b"".join(map(json_bytes, records)))
    prepare(sources, tmp_path)

    def no_renderer(*args, **kwargs):
        raise FileNotFoundError("No Poppler")

    monkeypatch.setattr(review.subprocess, "run", no_renderer)
    assert main(["review"]) == 0
    page = (tmp_path / "review.html").read_text(encoding="utf-8")
    assert page.count("<article>") == 6 and "original.pdf#page=4" in page
    assert "<iframe" in page and "4(b)" in page
    assert "&lt;script&gt;" in page and "<script>" not in page
    with pytest.raises(ValueError, match="S1"):
        review.write_review((), tmp_path)


def test_mixed_success_and_updated_revision(local, tmp_path):
    sources, _, _ = local
    s3 = sources[2].model_copy(update={"sha256": "f" * 64})
    (tmp_path / s3.id / s3.sha256).mkdir(parents=True)
    result = prepare((sources[0], s3), tmp_path)
    assert "revision" in result.rejected["S3"]
    assert len(result.passages) == 6
    assert {p.source_id for p in result.passages} == {"S1"}


@pytest.mark.parametrize("filename", ["original.pdf", "pages-native.jsonl"])
def test_warm_library_rechecks_bytes_and_reviews(local, tmp_path, monkeypatch, filename):
    from bankassist.platform import source_registry
    from bankassist.policy.evidence import record

    sources, folder, records = local
    calls = []

    def extract(source, pdf):
        calls.append(source.id)
        return records

    monkeypatch.setattr(passages, "extract", extract)
    monkeypatch.setattr(source_registry, "read_catalog", lambda: sources)
    library = source_registry.Library(tmp_path)
    first, _ = library.scan()
    assert len(first) == 6
    item = first["S1:1(a)"]
    record(tmp_path / "policy", item.passage, item.revision, "withdrawn")
    repeated, _ = library.scan()
    assert repeated["S1:1(a)"].extraction == "withdrawn"
    assert calls == ["S1"]
    path = folder / filename
    raw = path.read_bytes()
    path.write_bytes(raw[:-1] + b"!")
    items, issues = library.scan()
    assert not items and "S1" in issues
    path.unlink()
    assert not library.scan()[0]
    path.write_bytes(raw)
    assert library.scan()[0] == repeated
    # Catalog changes also require a fresh extraction.
    newer = sources[0].model_copy(update={"edition": "Other edition"})
    monkeypatch.setattr(source_registry, "read_catalog", lambda: (newer,))
    count = len(calls)
    assert library.scan()[0]["S1:1(a)"].passage.edition == newer.edition
    assert len(calls) == count + 1
