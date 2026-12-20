# 04 · Follow one PDF from URL to page records

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

Trace S1 first. Begin at line 143, enter line 115 for S1 and follow the helper calls as needed. Compare that with S2, which returns at line 117. For S4, an image-only leaflet, inspect lines 96–101.

There are three different questions. Did the bytes match the registered file? Did text extraction work? Did a policy reviewer approve the content? A successful download answers only the first question.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [bankassist/collection.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/collection.py)

### Tools and limits

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Collect pinned PDFs into a local, versioned research store. No policy is approved here."""` | State the collection boundary. The tool collects evidence without granting policy approval. |
| 3 | `import hashlib` | Compute the SHA-256 digest used for file identity. |
| 4 | `import io` | Treat bytes already in memory like a file. |
| 5 | `import json` | Encode structured data as JSON. |
| 6 | `import os` | Replace files through an operating-system operation. |
| 7 | `import subprocess` | Run the optional external OCR tools. |
| 8 | `import tempfile` | Give an in-progress write a unique temporary filename. |
| 9 | `import urllib.request` | Use Python's built-in web client. |
| 10 | `from datetime import UTC, datetime` | Capture a time with an explicit UTC timezone. |
| 11 | `from http.client import HTTPException` | Recognise errors in web responses, including interrupted transfers. |
| 12 | `from pathlib import Path` | Handle file paths. |
| 14 | `from pypdf import PdfReader` | Read PDF structure and page contents. |
| 15 | `from pypdf.errors import PyPdfError` | Catch errors produced by the PDF library. |
| 17 | `from .catalog import STORE, Source` | Import the default storage location and the source model. |
| 19 | `MAX_BYTES = 25 * 1024 * 1024` | Define a limit of 25 times 1,024 times 1,024 bytes for each downloaded document. |

### Get the document

| Line | Code | What it does |
| ---: | --- | --- |
| 22 | `class NoRedirect(urllib.request.HTTPRedirectHandler):` | Extend the standard handler that normally follows redirects. |
| 23 | `"""A new URL must be reviewed before being added to the register."""` | Document why this project wants to review changed destinations. |
| 25 | `def redirect_request(self, req, fp, code, msg, headers, newurl):` | Receive the information that Python supplies when a site redirects. |
| 26 | `return None` | Decline to construct a follow-up request. The original redirect will be handled as a failure. |
| 29 | `def download(source: Source) -> bytes:` | Define a function that takes a registered source and returns file bytes. |
| 30 | `opener = urllib.request.build_opener(NoRedirect)` | Build an opener with the custom redirect behaviour. |
| 31 | `request = urllib.request.Request(source.url, headers={"Accept": "application/pdf"})` | Request a PDF from the listed URL. A server can still respond with something else. |
| 32 | `with opener.open(request, timeout=25) as response:` | Open the connection with a timeout for blocking operations. The with statement closes the response afterwards. |
| 33 | `return response.read(MAX_BYTES + 1)` | Read at most one byte beyond the permitted size. That extra byte tells the next check the response was too large. |

### Verify before using the download

| Line | Code | What it does |
| ---: | --- | --- |
| 36 | `def verify(source: Source, raw: bytes) -> None:` | Take the source record and the downloaded or cached bytes. Success requires no return value. |
| 37–38 | `if len(raw) > MAX_BYTES:`<br>`raise ValueError("PDF exceeds 25 MiB")` | Reject an oversized response before parsing it. |
| 39–40 | `if not raw.startswith(b"%PDF-"):`<br>`raise ValueError("Expected a PDF, possibly a blocked download")` | Check the file prefix. A server may return an HTML error page with a success code. |
| 41 | `if hashlib.sha256(raw).hexdigest() != source.sha256:` | Compute a digest over the exact bytes and compare its hexadecimal form with the registered value. |
| 42 | `raise ValueError("Source changed or file is incomplete. Review the official revision")` | Reject different bytes. A legitimate new edition would also need review and a new registered digest. |

### Write without exposing a half-written result

| Line | Code | What it does |
| ---: | --- | --- |
| 45 | `def write_atomic(path: Path, payload: bytes) -> None:` | Accept a destination path and bytes ready for storage. |
| 46 | `path.parent.mkdir(parents=True, exist_ok=True)` | Create missing parent directories. Reuse them on a later run. |
| 47 | `with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:` | Open a unique temporary file in the destination directory, keeping it after the handle closes. |
| 48 | `temp = Path(tmp.name)` | Remember its name as a Path. |
| 49 | `try:` | Make sure cleanup is attempted whether the write works or fails. |
| 50 | `temp.write_bytes(payload)` | Write all bytes into the temporary file. |
| 51 | `os.replace(temp, path)` | Replace the destination after the write succeeds. This protects an individual file, not the whole collection as a transaction. |
| 52 | `finally:` | Run cleanup on both success and failure. |
| 53 | `temp.unlink(missing_ok=True)` | Remove any leftover temporary file. If replacement succeeded, the temporary name is already gone. |
| 56 | `def json_bytes(record: dict) -> bytes:` | Define a JSON encoder shared by page records and reports. |
| 57 | `return (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")` | Sort keys, keep Unicode readable, add one newline and encode to UTF-8. Joining these records produces JSON Lines. |

### Optional OCR for a scanned page

| Line | Code | What it does |
| ---: | --- | --- |
| 60 | `def ocr_page(raw: bytes, page: int) -> str:` | Take PDF bytes and a one-based page number. OCR stands for optical character recognition. |
| 61 | `"""Optional tools for scans. Even successful OCR stays in the manual review queue."""` | State the review requirement for machine-read text. |
| 62–63 | `image = subprocess.run(`<br>`[` | Begin a subprocess call with a list of arguments. Each item is a separate command argument. |
| 64 | `"pdftoppm",` | Select the Poppler program that renders PDF pages. |
| 65–66 | `"-f",`<br>`str(page),` | Set the first page to render. |
| 67–68 | `"-l",`<br>`str(page),` | Set the last page to the same number. Only one page is requested. |
| 69 | `"-singlefile",` | Produce one image without a sequence of output files. |
| 70–71 | `"-scale-to",`<br>`"2200",` | Scale the long side of the rendered page to 2,200 pixels. |
| 72 | `"-png",` | Select PNG output. |
| 73 | `"-",` | Use the standard input stream as the PDF source. |
| 74 | `],` | End the argument list. |
| 75 | `input=raw,` | Pipe the PDF bytes into the command. |
| 76 | `capture_output=True,` | Capture the output so it can be passed to another program. |
| 77 | `check=True,` | Raise an error if the renderer fails. |
| 78 | `timeout=45,` | Limit this process to 45 seconds. |
| 79 | `).stdout` | Save the image bytes from standard output. |
| 80 | `text = subprocess.run(` | Start the second subprocess. |
| 81 | `["tesseract", "stdin", "stdout", "-l", "eng"],` | Ask Tesseract to read an image from standard input and write recognised English text to standard output. |
| 82 | `input=image,` | Supply the image from line 79. |
| 83 | `capture_output=True,` | Capture the text and diagnostic streams. |
| 84 | `check=True,` | Treat a nonzero exit as a failure. |
| 85 | `timeout=45,` | Give this second command its own timeout. |
| 86 | `).stdout` | Take the output bytes. |
| 87 | `return text.decode("utf-8").strip()` | Decode them as UTF-8 and trim outer whitespace. Reading English scans does not establish Hindi OCR support. |

### Produce one record per PDF page

| Line | Code | What it does |
| ---: | --- | --- |
| 90 | `def extract(source: Source, raw: bytes, *, ocr: bool = False) -> list[dict]:` | Define a function returning a list of dictionaries. The star requires the OCR switch to be passed by name. |
| 91 | `reader = PdfReader(io.BytesIO(raw))` | Wrap the PDF in an in-memory stream for the reader. |
| 92 | `if reader.is_encrypted or len(reader.pages) != source.pages:` | Check for encryption or a page count different from the registered edition. |
| 93 | `raise ValueError("Unexpected PDF encryption or page count")` | Reject an unsupported document before producing a misleading page list. |
| 94 | `records = []` | Start an empty list for this one PDF. |
| 95 | `for number, page in enumerate(reader.pages, start=1):` | Pair each page with its PDF position, starting at 1 so a reviewer can navigate to it. |
| 96 | `text = (page.extract_text() or "").strip()` | Extract embedded text. Convert a missing result to an empty string and trim whitespace. |
| 97 | `method = "embedded" if text else "needs_ocr"` | Label pages with text as embedded. Mark empty ones for OCR. Garbled but nonempty text still needs human inspection. |
| 98 | `if not text and ocr:` | Only attempt OCR for a blank page when the caller enabled the option. |
| 99 | `text = ocr_page(raw, number)` | Send that page to the OCR helper at line 60. |
| 100–101 | `if text:`<br>`method = "ocr_unreviewed"` | A nonempty result receives the unreviewed OCR label. A blank result remains flagged for OCR. |
| 102–103 | `records.append(`<br>`{` | Begin appending a dictionary to the list. |
| 104 | `"source_id": source.id,` | Identify the source entry. |
| 105 | `"sha256": source.sha256,` | Identify the exact edition by its file digest. |
| 106 | `"page": number,` | Keep the one-based PDF page number. |
| 107 | `"method": method,` | Store how the text was obtained. |
| 108 | `"text": text,` | Save the page text, even if it is empty. |
| 109 | `"review_status": source.review_status,` | Preserve the candidate status from the source. |
| 110–111 | `}`<br>`)` | Close the dictionary and append operation. |
| 112 | `return records` | Return the ordered page records. |

### Collect one source

| Line | Code | What it does |
| ---: | --- | --- |
| 115 | `def collect_one(source: Source, store: Path, *, offline: bool, refresh: bool, ocr: bool) -> dict:` | Define the operation for one source. Its three switches must be passed by name. |
| 116–117 | `if source.sha256 is None:`<br>`return {"id": source.id, "status": "reference_only"}` | A missing digest means link-only. Return its status before opening a network connection. |
| 118 | `folder = store / source.id / source.sha256` | Give each ID and digest a different directory. A new version gets a separate location. |
| 119 | `pdf = folder / "original.pdf"` | Choose the local name of the original PDF. |
| 120 | `cached = pdf.is_file() and not refresh` | A file counts as a cache hit only when it exists and refresh is off. |
| 121–122 | `if offline and not cached:`<br>`raise ValueError("No local PDF for this revision")` | Offline mode cannot supply a missing copy. Return an explicit failure to the outer loop by raising an exception. |
| 123 | `raw = pdf.read_bytes() if cached else download(source)` | Choose between reading the cached PDF and downloading the source. |
| 124 | `verify(source, raw)` | Verify either path. A cached copy might have changed on disk. |
| 125–126 | `if not cached:`<br>`write_atomic(pdf, raw)` | Write a newly obtained PDF only after the byte checks pass. |
| 127 | `mode = "ocr" if ocr else "native"` | Choose a separate filename for a run that allows OCR. |
| 128 | `pages = extract(source, raw, ocr=ocr)` | Extract all pages. A parsing error may leave a verified PDF available for later inspection. |
| 129 | `write_atomic(folder / f"pages-{mode}.jsonl", b"".join(json_bytes(p) for p in pages))` | Encode the dictionaries as lines, join their bytes and save the full result for this mode. |
| 130 | `return {` | Begin a small per-document report without including the entire extracted text. |
| 131–132 | `"id": source.id,`<br>`"sha256": source.sha256,` | Identify the publication and its file version. |
| 133 | `"status": "verified_bytes",` | This status describes file identity. Some of its pages may still need OCR. |
| 134–135 | `"edition": source.edition,`<br>`"url": source.url,` | Store the edition and source link for later verification. |
| 136 | `"cached": cached,` | Record whether the input came from the cache. |
| 137 | `"pages": len(pages),` | Count all pages, including blank ones. |
| 138 | `"needs_ocr": [p["page"] for p in pages if p["method"] == "needs_ocr"],` | Build a list of pages that still need text recognition. |
| 139 | `"ocr_unreviewed": [p["page"] for p in pages if p["method"] == "ocr_unreviewed"],` | Build another list for pages with OCR text waiting for a reviewer. |
| 140 | `}` | Finish the report. |

### Collect the requested group

| Line | Code | What it does |
| ---: | --- | --- |
| 143 | `def collect(` | Begin the outer function, called once per collection run. |
| 144 | `sources: tuple[Source, ...],` | Take the validated tuple of sources. |
| 145 | `store: Path = STORE,` | Default to the project's local data directory. Tests can supply an isolated directory. |
| 146 | `*,` | Require named arguments for the optional switches. |
| 147–149 | `offline: bool = False,`<br>`refresh: bool = False,`<br>`ocr: bool = False,` | Set offline, refresh and OCR to false unless requested. |
| 150 | `) -> dict:` | Indicate that the function returns a report dictionary. |
| 151–152 | `if offline and refresh:`<br>`raise ValueError("Choose offline or refresh")` | Reject contradictory choices even if another Python function bypassed the CLI parser. |
| 153 | `results = []` | Create the list of individual outcomes. |
| 154 | `for source in sources:` | Process sources one at a time. |
| 155 | `try:` | Begin a separate error boundary for this source. |
| 156 | `entry = collect_one(source, store, offline=offline, refresh=refresh, ocr=ocr)` | Pass the source, folder and switches to the one-document function. |
| 157 | `except (OSError, HTTPException, ValueError, PyPdfError, subprocess.SubprocessError) as exc:` | Catch the listed file, network, validation, PDF and subprocess errors. Unexpected programming errors may still propagate. |
| 158 | `entry = {"id": source.id, "status": "failed", "error": str(exc)}` | Build a failure record for the affected source so the next source can run. |
| 159 | `results.append(entry)` | Save the result on both paths. |
| 160 | `report = {` | Start the report after all source attempts. |
| 161 | `"checked_utc": datetime.now(UTC).isoformat(),` | Store the time the report was assembled in UTC. |
| 162 | `"mode": "ocr" if ocr else "native",` | Record which extraction mode was requested. |
| 163 | `"sources": results,` | Attach the detailed results. |
| 164 | `"verified": sum(r["status"] == "verified_bytes" for r in results),` | Count successful byte verifications. Python sums true values as ones. |
| 165 | `"failed": sum(r["status"] == "failed" for r in results),` | Count failed attempts. |
| 166 | `"references": sum(r["status"] == "reference_only" for r in results),` | Count intentional link-only skips separately from failures. |
| 167–168 | `"pages": sum(r.get("pages", 0) for r in results),`<br>`}` | Sum reported page counts. Entries without a page count contribute zero. |
| 169 | `write_atomic(store / "last-run.json", json_bytes(report))` | Save the latest run summary. A single-source run also replaces this file. |
| 170 | `return report` | Return the same report to the caller. |

## Try it

Assume a test group contains S1, S2 and S4, both available PDFs match, and OCR is off. Predict the report. Two files verify, one is reference-only, zero fail and the run sees six pages. S4 page 1 still needs OCR.

A useful debugging exercise is to put a breakpoint at line 124 and inspect the byte count, then at line 97 to compare a text page with a scanned one. Do this in the study copy using the public sources only.

[Previous lesson](03-catalog.md) · [Back to the plan](../phase-2-plan.md) · [Next lesson](05-preview-api.md)
