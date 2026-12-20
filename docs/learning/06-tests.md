# 06 · Learn from the failure tests

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

A test makes a prediction and checks it. When you read an assertion, say what must be true for that line to pass. A fixture supplies repeatable input. A temporary folder keeps the tests away from your actual documents.

At this revision pytest collects 10 catalog cases, 5 collection cases and 5 API or command cases. The [business scenarios](../acceptance-tests.md) are a different set of proposed checks for the future support product.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [tests/test_catalog.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/tests/test_catalog.py)

### Is the catalog coherent?

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `import json` | Encode test data as JSON. |
| 2 | `from typing import get_args` | Read the allowed values from a Literal type. |
| 4 | `import pytest` | Use pytest helpers. |
| 5 | `from pydantic import ValidationError` | Catch the specific error type raised by Pydantic. |
| 7 | `from bankassist.catalog import Source, Topic, read_catalog` | Import the real catalog model, topic definition and loader. |
| 10 | `def test_pilot_coverage():` | Define the coverage check. |
| 11 | `sources = read_catalog()` | Load the project's real register. |
| 12 | `assert set(get_args(Topic)) == {t for s in sources if s.sha256 for t in s.topics}` | Compare the complete topic set with all topics appearing in pinned documents. This verifies labels, not the quality of the content. |
| 13 | `assert all(s.review_status == "candidate" for s in sources)` | Confirm that every record remains a candidate. |

### Turn one test into eight

| Line | Code | What it does |
| ---: | --- | --- |
| 16–18 | `@pytest.mark.parametrize(`<br>`"change",`<br>`[` | Ask pytest to call the next function once per change dictionary. |
| 19 | `{"id": "../S1"},` | An ID containing parent directory syntax should fail. |
| 20 | `{"url": "http://rbi.org.in/foo.pdf"},` | A non-HTTPS link should fail. |
| 21 | `{"url": "https://rbi.org.in.example.com/f.pdf"},` | A lookalike hostname should fail. |
| 22 | `{"url": "https://www.npci.org.in/doc.pdf"},` | The NPCI host cannot belong to the RBI example. |
| 23 | `{"review_status": "approved"},` | A record cannot grant itself approval. |
| 24 | `{"sha256": None},` | Dropping the digest but keeping the page count breaks the snapshot pair. |
| 25 | `{"sections": []},` | An empty section list would leave no citation target. |
| 26 | `{"topics": ["upi", "upi"]},` | A repeated topic should fail. |
| 27–28 | `],`<br>`)` | End the list and the decorator. |
| 29 | `def test_invalid_source(change):` | Accept one case at a time. |
| 30 | `data = read_catalog()[0].model_dump()` | Convert the first valid record into a normal dictionary. |
| 31 | `with pytest.raises(ValidationError):` | Expect validation to fail for the changed version. |
| 32 | `Source.model_validate(data \| change)` | Merge the change into a copy and ask the real model to validate it. The right-hand dictionary wins on duplicate keys. |
| 35 | `def test_duplicate_source(tmp_path):` | Let pytest supply an isolated temporary directory. |
| 36 | `item = read_catalog()[0].model_dump()` | Get a valid original entry. |
| 37 | `path = tmp_path / "sources.json"` | Pick a file path under the test directory. |
| 38 | `path.write_text(json.dumps([item, item]), encoding="utf-8")` | Write two copies of the record in the same list. |
| 39 | `with pytest.raises(ValueError, match="Duplicate"):` | Expect a duplicate error and check the wording. |
| 40 | `read_catalog(path)` | Call the real loader against only the temporary file. |

## [tests/test_collection.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/tests/test_collection.py)

### Construct a PDF without using the internet

| Line | Code | What it does |
| ---: | --- | --- |
| 1–3 | `import hashlib`<br>`import io`<br>`import json` | Import digest, in-memory file and JSON helpers. |
| 5 | `import pytest` | Import the testing framework. |
| 6 | `from pypdf import PdfWriter` | Use a PDF writer to create a tiny sample. |
| 8–10 | `from bankassist import collection`<br>`from bankassist.catalog import read_catalog`<br>`from bankassist.preview import page_matches` | Import the production collector, register and search generator. |
| 13 | `@pytest.fixture` | Mark the next function as a reusable pytest fixture. |
| 14 | `def snapshot():` | Name the fixture snapshot. Tests request it through a parameter with this name. |
| 15 | `raw = io.BytesIO()` | Allocate a binary buffer. |
| 16 | `writer = PdfWriter()` | Create the writer. |
| 17 | `writer.add_blank_page(width=90, height=120)` | Create one blank page so the OCR path can be tested. |
| 18 | `writer.write(raw)` | Save the document in the buffer. |
| 19 | `content = raw.getvalue()` | Get its raw bytes. |
| 20 | `src = read_catalog()[0].model_copy(` | Copy a registered source just for testing. The original file is untouched. |
| 21–25 | `update={`<br>`"pages": 1,`<br>`"sha256": hashlib.sha256(content).hexdigest(),`<br>`}`<br>`)` | Override the page count and digest to match the synthetic one-page PDF. This copy is for controlled test data. |
| 26 | `return src, content` | Return the test source together with the bytes. |

### Check cache behaviour

| Line | Code | What it does |
| ---: | --- | --- |
| 29 | `def test_cache_and_revision_protection(snapshot, tmp_path, monkeypatch):` | Request the fixture, scratch folder and helper for temporary function replacement. |
| 30 | `src, data = snapshot` | Unpack the pair. |
| 31 | `monkeypatch.setattr(collection, "download", lambda _: data)` | Replace the downloader with a function returning the test bytes. |
| 32 | `result = collection.collect((src,), tmp_path)` | Run the production collector on a one-item tuple. The trailing comma creates a tuple. |
| 33 | `assert result["verified"] == 1` | Expect exactly one successful file. |
| 34 | `assert result["sources"][0]["needs_ocr"] == [1]` | Confirm the empty page was flagged rather than silently dropped. |
| 35–36 | `folder = tmp_path / src.id / src.sha256`<br>`record = json.loads((folder / "pages-native.jsonl").read_text(encoding="utf-8"))` | Compute the expected version folder and parse the single saved JSON line. |
| 37 | `assert record["page"] == 1 and record["source_id"] == src.id` | Verify its page number and source ID. |
| 38 | `monkeypatch.setattr(collection, "download", lambda _: pytest.fail("Unexpected network request"))` | Replace the network call with an immediate test failure if invoked. |
| 39 | `assert collection.collect((src,), tmp_path)["sources"][0]["cached"]` | Confirm a repeat run reuses the cache. |
| 40 | `assert collection.collect((src,), tmp_path, offline=True)["verified"] == 1` | Check offline access to the verified copy. |
| 41 | `monkeypatch.setattr(collection, "download", lambda _: data + b"modified")` | Simulate a publisher serving changed bytes. |
| 42 | `assert collection.collect((src,), tmp_path, refresh=True)["failed"] == 1` | A refresh should detect the mismatch and report one failure. |
| 43 | `assert (folder / "original.pdf").read_bytes() == data` | Check that the previous file was preserved. |
| 44 | `(folder / "original.pdf").write_bytes(data + b"changed on disk")` | Simulate corruption of the temporary local copy. |
| 45 | `assert collection.collect((src,), tmp_path, offline=True)["failed"] == 1` | Confirm offline mode still checks file integrity. |

### Distinguish missing input from an intentional skip

| Line | Code | What it does |
| ---: | --- | --- |
| 48–49 | `def test_link_only_records_are_not_fetched(snapshot, tmp_path, monkeypatch):`<br>`src, _ = snapshot` | Request a source and ignore the fixture bytes. |
| 50 | `ref = src.model_copy(update={"sha256": None, "pages": None})` | Construct a link-only test record. |
| 51 | `monkeypatch.setattr(collection, "download", lambda _: pytest.fail("Unexpected network request"))` | Fail immediately if a download is attempted. |
| 52 | `assert collection.collect((ref,), tmp_path)["references"] == 1` | Expect a reference-only count for the unpinned record. |
| 53 | `assert collection.collect((src,), tmp_path, offline=True)["failed"] == 1` | The pinned record with no cache must fail in offline mode. |

### Test OCR and preview together

| Line | Code | What it does |
| ---: | --- | --- |
| 56–57 | `def test_ocr_keeps_native_rows_and_flags_text(snapshot, tmp_path, monkeypatch):`<br>`src, data = snapshot` | Request and unpack the blank PDF fixture. |
| 58 | `monkeypatch.setattr(collection, "download", lambda _: data)` | Supply local fixture bytes instead of a download. |
| 59 | `monkeypatch.setattr(collection, "ocr_page", lambda *_: "ATM  cash\n not dispensed")` | Replace OCR with predictable text containing extra spaces and a newline. |
| 60 | `collection.collect((src,), tmp_path)` | Produce native page records first. |
| 61 | `result = collection.collect((src,), tmp_path, offline=True, ocr=True)` | Use the cached copy and generate a separate OCR run. |
| 62 | `assert result["sources"][0]["ocr_unreviewed"] == [1]` | The recognised page must be marked for review. |
| 63 | `assert not list(page_matches((src,), "cash", tmp_path))` | Confirm native extraction still contains no match for cash. |
| 64 | `hits = list(page_matches((src,), "CASH NOT", tmp_path, ocr=True))` | Search the OCR file with uppercase words and ordinary spacing. Convert the results to a list. |
| 65–67 | `assert hits[0]["method"] == "ocr_unreviewed"`<br>`assert hits[0]["page"] == 1`<br>`assert hits[0]["id"] == src.id` | The first result must carry its OCR flag, correct page and correct source ID. |

### Keep partial failures visible

| Line | Code | What it does |
| ---: | --- | --- |
| 70–71 | `def test_partial_failure_is_visible(snapshot, tmp_path, monkeypatch):`<br>`src, data = snapshot` | Get the usual PDF and metadata. |
| 72 | `bad = src.model_copy(update={"id": "S22"})` | Make a second source ID for the failure. |
| 73 | `monkeypatch.setattr(collection, "download", lambda s: data if s == src else b"<html>error")` | Return real fixture bytes for the good source and error HTML for the other. |
| 74 | `result = collection.collect((bad, src), tmp_path)` | Try the bad source first. The loop must still reach the good one. |
| 75 | `assert (result["failed"], result["verified"]) == (1, 1)` | Expect one failure alongside one success. |
| 76 | `assert not (tmp_path / bad.id).exists()` | Reject invalid bytes before writing a directory for that source. |
| 77 | `assert json.loads((tmp_path / "last-run.json").read_text(encoding="utf-8")) == result` | Verify the saved report matches the function's return value. |

### Test two limits cheaply

| Line | Code | What it does |
| ---: | --- | --- |
| 80–81 | `def test_size_and_page_count(snapshot, monkeypatch):`<br>`src, data = snapshot` | Load the synthetic one-page file. |
| 82–83 | `with pytest.raises(ValueError, match="page count"):`<br>`collection.extract(src.model_copy(update={"pages": 2}), data)` | Claim there should be two pages. The reader must reject the discrepancy. |
| 84 | `monkeypatch.setattr(collection, "MAX_BYTES", 8)` | Temporarily reduce the size limit to eight bytes to avoid generating a very large file. |
| 85–86 | `with pytest.raises(ValueError, match="exceeds"):`<br>`collection.verify(src, data)` | Confirm the original fixture now exceeds the limit and is refused. |

## [tests/test_api.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/tests/test_api.py)

### Exercise routes without starting a network server

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `import asyncio` | Load the standard library's asynchronous event loop support. |
| 3–4 | `import httpx`<br>`import pytest` | Load the HTTP client and testing framework. |
| 6–8 | `from bankassist.__main__ import main`<br>`from bankassist.api import create_app`<br>`from bankassist.catalog import read_catalog` | Import the command function, web application factory and register loader. |
| 11 | `def test_catalog_api():` | Declare a test pytest can discover. |
| 12 | `async def exercise():` | Define an inner asynchronous function. The client calls within it can use await. |
| 13 | `transport = httpx.ASGITransport(app=create_app())` | Connect the test client directly to an application in memory. |
| 14 | `async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:` | Give relative paths a base URL. The custom transport handles requests in-process. |
| 15 | `health = (await client.get("/health")).json()` | Ask for health and decode the result. |
| 16 | `assert health["registered"] == len(read_catalog())` | Check the response count against the actual register length. |
| 17 | `assert health["mode"] == "research"` | Confirm the API labels itself as research. |
| 18–19 | `result = await client.get("/v1/sources?publisher=RBI&topic=cards")`<br>`entries = result.json()` | Request the two filters together and decode the JSON. |
| 20–22 | `assert entries and all(`<br>`"cards" in s["topics"] and s["publisher"] == "RBI" for s in entries`<br>`)` | Require a nonempty result and verify that every returned source satisfies both filters. |
| 23 | `assert (await client.get("/v1/sources/S1")).json()["id"] == "S1"` | A known ID should come back with the matching identity. |
| 24 | `assert (await client.get("/v1/sources/S999")).status_code == 404` | An unknown ID should return 404. |
| 25 | `assert (await client.get("/v1/sources?topic=loan")).status_code == 422` | An unsupported topic should fail parameter validation with 422. |
| 26 | `assert (await client.post("/v1/sources")).status_code == 405` | The read-only list route should respond to POST with 405. |
| 27–28 | `assert (await client.get("/docs")).status_code == 200`<br>`assert (await client.get("/openapi.json")).status_code == 200` | Check that the documentation and machine-readable API specification load. |
| 30 | `asyncio.run(exercise())` | Run the inner asynchronous function so the assertions actually execute. |

### Check the terminal contract

| Line | Code | What it does |
| ---: | --- | --- |
| 33 | `def test_catalog_cli(capsys):` | Receive a pytest fixture that captures printed output. |
| 34 | `assert main(["catalog"]) == 0` | Call the catalog command with an explicit argument list and check its zero exit code. |
| 35 | `assert "RBI" in capsys.readouterr().out` | Check that the captured output mentions RBI. |
| 38–40 | `@pytest.mark.parametrize(`<br>`"args",`<br>`[` | Set up a list of three argument combinations for one test. |
| 41 | `["collect", "--source", "bad"],` | Unknown source ID. |
| 42 | `["collect", "--refresh", "--offline"],` | Mutually exclusive collection switches. |
| 43 | `["find", " "],` | A phrase with only whitespace. |
| 44–45 | `],`<br>`)` | Complete the parameter list. |
| 46 | `def test_cli_rejects_invalid_arguments(args):` | Receive one argument list. |
| 47 | `with pytest.raises(SystemExit) as exc:` | Expect the parser to stop the command with SystemExit and capture the exception. |
| 48 | `main(args)` | Run the real command handler. |
| 49 | `assert exc.value.code == 2` | Check for usage-error exit code 2. |

## Try it

In the study environment, run `python -m pytest --collect-only -q` to see which tests pytest discovered. Then run `python -m pytest -q -k cache_and_revision` to focus on one scenario.

Why does the collection test use a blank PDF? A blank page forces the no-text branch without depending on a bank website or a real document.

[Previous lesson](05-preview-api.md) · [Back to the plan](../phase-2-plan.md) · [Next lesson](07-tooling.md)
