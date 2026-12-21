# A Python walkthrough with one banking document

**Goal** — Predict which function runs next and what it returns. Use S1, the five-page RBI payments document, as the example. The [original seven lessons](01-setup.md) annotate the Phase 1 code at `54e35f0`. This exercise follows the calls in execution order. [The new retrieval lab](../retrieval.md) starts after these steps.

## 1. Python starts a script

In Windows Command Prompt at the project root, try the first line, then the second.

```bat
py scripts\setup.py --help
py scripts\setup.py
```

The help command displays the options and exits during argument parsing. The second command does the setup. It can install dependencies. Neither command requests any banking PDFs.

| Execution order in [setup.py](../../scripts/setup.py) | What happens |
| --- | --- |
| Imports and constants | `pathlib.Path` builds paths. `__file__` identifies the script. `parents[0]` is its folder and `parents[1]` is the project root. `os.name` selects the Windows or Unix path to Python. |
| Function definitions | Python remembers `run(*args)` and `main()`. Their bodies wait for a call. The `*` gathers positional arguments into a tuple. |
| `if __name__ == "__main__"` | Direct execution calls `main()`. Importing the module alone skips this block. |
| `main()` | `argparse` reads the flags. `sys` supplies the version and interpreter. The script checks Python and creates or reuses `.venv`. |
| Calls to `run()` | `subprocess.run` executes each command from the root. `check=True` raises an exception on a nonzero exit. The script checks dependencies, validates the register and runs tests. With `--collect`, it then requests all registered downloads. |

A **function** is a named operation. For example, `run(PYTHON, "-m", "pytest", "-q")` passes four arguments to `run`. Its task is to start a separate Python process that runs the tests. The command below does the same test step by itself.

```bat
.venv\Scripts\python.exe -m pytest -q
```

## 2. Classes describe the data

Open a Python prompt with `.venv\Scripts\python.exe`. Try this code one line at a time.

```python
from bankassist.catalog import read_catalog

sources = read_catalog()
by_id = {item.id: item for item in sources}
s1 = by_id["S1"]
print(type(sources).__name__, len(sources))
print(type(s1).__name__, s1.publisher, s1.pages)
print(type(s1.sections[-1]).__name__, s1.sections[-1].locator)
print(by_id["S2"].sha256 is None)
```

Expected for the current register.

```text
tuple 11
Source RBI 5
Section p. 4, row 4(b)
True
```

A **class** describes objects with the same structure and behaviour. An **instance** is one such object. [catalog.py](../../bankassist/catalog.py) defines two classes derived from Pydantic's `BaseModel`. `Source` represents a document. `Section` represents a location and subject inside it. `s1` is one Source instance. `s1.sections[-1]` selects its last Section.

`read_catalog()` reads [the register](../../data/sources.json). Pydantic's `TypeAdapter` converts the JSON into a tuple of validated objects. `Source.check_source()` is a **method**, a function on the class. Its `self` refers to the instance under validation. It checks the URL against the publisher and requires a fingerprint and page count together. The outer function checks duplicates across documents.

Test a bad record in memory without editing the file.

```python
from bankassist.catalog import Source
from pydantic import ValidationError

try:
    Source.model_validate(s1.model_dump() | {"pages": None})
except ValidationError as error:
    print(error.errors()[0]["msg"])

```

The error mentions the missing pair. The `|` operator merged two dictionaries into a new one. S1 still has five pages. Run `exit()` to return to Command Prompt.

## 3. Follow a command to a PDF

```bat
.venv\Scripts\python.exe -m bankassist collect --source S1
```

1. `-m` runs a module. Python loads [the package](../../bankassist/__init__.py) and runs [its command entry point](../../bankassist/__main__.py). The entry point calls `main()` and passes its return code to `sys.exit`.
2. `argparse` selects `collect` and the ID `S1`. `read_catalog()` validates the register. The CLI filters the tuple to one source.
3. [collection.collect()](../../bankassist/collection.py) loops over the selected sources. `collect_one()` looks for the matching cached PDF. S2 would end here as `reference_only` because it lacks a pinned file.
4. When needed, `download()` uses `urllib.request`. The `NoRedirect` class overrides the default redirect handler. A different destination requires manual review. `--offline` forbids a download and `--refresh` requests a fresh copy.
5. `verify()` checks size, the PDF header and the SHA-256 digest. `write_atomic()` uses a temporary file and `os.replace`. File identity alone cannot establish policy approval.
6. `extract()` uses `io.BytesIO` and `pypdf.PdfReader` to read PDF bytes in memory. It checks encryption and page count. `enumerate(..., start=1)` makes page numbers match what you see in a PDF viewer. Optional `ocr_page()` runs Poppler and Tesseract for scans. OCR text stays unreviewed.
7. `json_bytes()` serialises a page into one line of JSON. The collector writes the page records and a report. Check `data/local/last-run.json` for one verified source and five pages. If a source fails, the report captures the error and the CLI exits with code 1.

## 4. See what a generator returns

Reopen the project Python prompt and run this example after S1 has been collected.

```python
from bankassist.catalog import read_catalog
from bankassist.preview import page_matches

sources = tuple(s for s in read_catalog() if s.id == "S1")
hits = page_matches(sources, "cash not dispensed")
hit = next(hits, None)
print((hit["id"], hit["page"], hit["method"]) if hit else "No match")
print(next(page_matches(sources, "ATM se paise nahi nikle"), None))
```

[page_matches()](../../bankassist/preview.py) uses `yield`. Calling it creates a generator. Each `next()` runs until the next match or exhaustion. The first result in the recorded run was `('S1', 4, 'embedded')`. The second was `None`. The finder normalises spaces and case. It has no translation or meaning-based matching.

## 5. The API follows a different route

Exit Python. Run `.venv\Scripts\python.exe -m bankassist serve`. Uvicorn calls [create_app()](../../bankassist/api.py). It loads the register and defines three functions. The `@app.get(...)` decorators associate each function with an HTTP path. A browser request triggers the corresponding function.

| Try locally | Function | Observed with this register |
| --- | --- | --- |
| `http://127.0.0.1:8000/health` | `health()` | 11 registered, 9 pinned |
| `http://127.0.0.1:8000/v1/sources?topic=upi` | `list_sources()` | Metadata for the UPI entries |
| `http://127.0.0.1:8000/v1/sources/S1` | `source_detail()` | S1 metadata, HTTP 200. Replace S1 with S999 for HTTP 404. |

Stop with Ctrl+C. A successful health check can happen before downloading anything. It reads the register. The phrase finder needs local page records.

## 6. Check a failure on purpose

```bat
.venv\Scripts\python.exe -m pytest -q tests/test_collection.py -k cache_and_revision
```

In [the collection test](../../tests/test_collection.py), `pytest.fixture` creates a small test PDF, `tmp_path` isolates the files and `monkeypatch` replaces downloads with controlled bytes. One assertion checks that a changed download fails without replacing the previous good copy. [Catalog tests](../../tests/test_catalog.py) check bad inputs. [API tests](../../tests/test_api.py) use `httpx` and `asyncio` to call the application in memory.

**Checkpoint.** Why can a search return the right page yet still return the wrong evidence? Page 4 has separate rows for several transaction types. The next exercise [separates the rows and measures keyword ranking](../retrieval.md).
