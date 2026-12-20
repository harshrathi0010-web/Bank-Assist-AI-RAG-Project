"""Collect pinned PDFs into a local, versioned research store. No policy is approved here."""

import hashlib
import io
import json
import os
import subprocess
import tempfile
import urllib.request
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .catalog import STORE, Source

MAX_BYTES = 25 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A new URL must be reviewed before being added to the register."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(source: Source) -> bytes:
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(source.url, headers={"Accept": "application/pdf"})
    with opener.open(request, timeout=25) as response:
        return response.read(MAX_BYTES + 1)


def verify(source: Source, raw: bytes) -> None:
    if len(raw) > MAX_BYTES:
        raise ValueError("PDF exceeds 25 MiB")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Expected a PDF, possibly a blocked download")
    if hashlib.sha256(raw).hexdigest() != source.sha256:
        raise ValueError("Source changed or file is incomplete. Review the official revision")


def write_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_bytes(payload)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def json_bytes(record: dict) -> bytes:
    return (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def ocr_page(raw: bytes, page: int) -> str:
    """Optional tools for scans. Even successful OCR stays in the manual review queue."""
    image = subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-singlefile",
            "-scale-to",
            "2200",
            "-png",
            "-",
        ],
        input=raw,
        capture_output=True,
        check=True,
        timeout=45,
    ).stdout
    text = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng"],
        input=image,
        capture_output=True,
        check=True,
        timeout=45,
    ).stdout
    return text.decode("utf-8").strip()


def extract(source: Source, raw: bytes, *, ocr: bool = False) -> list[dict]:
    reader = PdfReader(io.BytesIO(raw))
    if reader.is_encrypted or len(reader.pages) != source.pages:
        raise ValueError("Unexpected PDF encryption or page count")
    records = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        method = "embedded" if text else "needs_ocr"
        if not text and ocr:
            text = ocr_page(raw, number)
            if text:
                method = "ocr_unreviewed"
        records.append(
            {
                "source_id": source.id,
                "sha256": source.sha256,
                "page": number,
                "method": method,
                "text": text,
                "review_status": source.review_status,
            }
        )
    return records


def collect_one(source: Source, store: Path, *, offline: bool, refresh: bool, ocr: bool) -> dict:
    if source.sha256 is None:
        return {"id": source.id, "status": "reference_only"}
    folder = store / source.id / source.sha256
    pdf = folder / "original.pdf"
    cached = pdf.is_file() and not refresh
    if offline and not cached:
        raise ValueError("No local PDF for this revision")
    raw = pdf.read_bytes() if cached else download(source)
    verify(source, raw)
    if not cached:
        write_atomic(pdf, raw)
    mode = "ocr" if ocr else "native"
    pages = extract(source, raw, ocr=ocr)
    write_atomic(folder / f"pages-{mode}.jsonl", b"".join(json_bytes(p) for p in pages))
    return {
        "id": source.id,
        "sha256": source.sha256,
        "status": "verified_bytes",
        "edition": source.edition,
        "url": source.url,
        "cached": cached,
        "pages": len(pages),
        "needs_ocr": [p["page"] for p in pages if p["method"] == "needs_ocr"],
        "ocr_unreviewed": [p["page"] for p in pages if p["method"] == "ocr_unreviewed"],
    }


def collect(
    sources: tuple[Source, ...],
    store: Path = STORE,
    *,
    offline: bool = False,
    refresh: bool = False,
    ocr: bool = False,
) -> dict:
    if offline and refresh:
        raise ValueError("Choose offline or refresh")
    results = []
    for source in sources:
        try:
            entry = collect_one(source, store, offline=offline, refresh=refresh, ocr=ocr)
        except (OSError, HTTPException, ValueError, PyPdfError, subprocess.SubprocessError) as exc:
            entry = {"id": source.id, "status": "failed", "error": str(exc)}
        results.append(entry)
    report = {
        "checked_utc": datetime.now(UTC).isoformat(),
        "mode": "ocr" if ocr else "native",
        "sources": results,
        "verified": sum(r["status"] == "verified_bytes" for r in results),
        "failed": sum(r["status"] == "failed" for r in results),
        "references": sum(r["status"] == "reference_only" for r in results),
        "pages": sum(r.get("pages", 0) for r in results),
    }
    write_atomic(store / "last-run.json", json_bytes(report))
    return report
