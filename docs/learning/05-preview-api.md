# 05 · Look up text and inspect the API

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

The question “Which documents mention a failed withdrawal?” can mean two different tasks. The terminal finder reads extracted text. The API filters descriptions in the catalog. You can use the API without downloading a single PDF.

Try the phrase `cash not dispensed`. In the original run this locates S1 page 4. A customer might instead write “the machine gave me nothing”. Different words explain why later sessions compare multiple search methods.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [bankassist/preview.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/preview.py)

### Prepare the phrase

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Local literal phrase lookup for reviewing PDFs before RAG indexing."""` | Describe the local research purpose. |
| 3 | `import json` | Decode one JSON object at a time. |
| 4 | `from collections.abc import Iterator` | Describe a stream of results with the Iterator type. |
| 5 | `from pathlib import Path` | Work with paths. |
| 7 | `from .catalog import STORE, Source` | Import the default local folder and source type. |
| 10 | `def page_matches(` | Begin defining a generator. Its body runs as the caller requests results. |
| 11 | `sources: tuple[Source, ...],` | Accept an ordered sequence of source records. |
| 12 | `phrase: str,` | Accept the words to look for. |
| 13 | `store: Path = STORE,` | Use the project data directory unless a test supplies its own. |
| 14 | `*,` | Require a named argument for the following switch. |
| 15 | `ocr: bool = False,` | Choose native files by default. |
| 16 | `) -> Iterator[dict]:` | Describe the yielded items as dictionaries. |
| 17 | `"""Read just the requested extraction mode and active revision. Never call a model."""` | Explain that lookup uses already extracted data. |
| 18 | `term = " ".join(phrase.split()).casefold()` | Split the phrase on whitespace, rejoin with a single space and fold case for a case-insensitive comparison. |
| 19–20 | `if not term:`<br>`raise ValueError("Provide a non-empty phrase")` | Reject input containing no searchable characters. |
| 21 | `mode = "ocr" if ocr else "native"` | Choose the suffix for the saved extraction file. |

### Inspect the active revision

| Line | Code | What it does |
| ---: | --- | --- |
| 22 | `for source in sources:` | Loop over the catalog. |
| 23–24 | `if not source.sha256:`<br>`continue` | Skip reference-only sources. |
| 25 | `path = store / source.id / source.sha256 / f"pages-{mode}.jsonl"` | Compute the exact JSON Lines path using source ID, digest and extraction mode. |
| 26–27 | `if not path.is_file():`<br>`continue` | Skip an absent extraction. Consequently, zero results may mean no data has been collected. |
| 28 | `with path.open(encoding="utf-8") as file:` | Open the text file with an explicit Unicode encoding. |
| 29 | `for line in file:` | Read one line at a time. |
| 30 | `row = json.loads(line)` | Turn the line into a Python dictionary. |
| 31–32 | `if row["source_id"] != source.id or row["sha256"] != source.sha256:`<br>`raise ValueError(f"Snapshot mismatch for {source.id}. Rebuild the extraction.")` | Verify that its source ID and digest agree with the selected version. Matching metadata does not revalidate the page text. |
| 33 | `text = " ".join(row["text"].split())` | Collapse whitespace in the page, including line breaks. |
| 34 | `pos = text.casefold().find(term)` | Look for the first position of the folded phrase in the folded text. |
| 35 | `if pos != -1:` | Continue only when the search returned a position other than minus one. Position zero is a valid hit. |
| 36 | `yield {` | Yield a result now. Resume the loop when the caller requests another result. |
| 37–39 | `"id": source.id,`<br>`"page": row["page"],`<br>`"method": row["method"],` | Return citation metadata and the extraction method. |
| 40 | `"excerpt": text[max(0, pos - 50) : pos + len(term) + 65],` | Slice approximately 50 characters before and 65 after the phrase. Clamp the start to zero. Case folding can change the length of some characters. |
| 41 | `}` | Finish the record. Multiple occurrences on the same page still produce one result. |

## [bankassist/api.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/api.py)

### Build the app

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Read-only local register API. No live customer input or policy decisions."""` | Explain the read-only scope. |
| 3 | `from fastapi import FastAPI, HTTPException` | Import the application class and HTTP error type. |
| 5 | `from .catalog import Publisher, Source, Topic, read_catalog` | Reuse the same types and loader as the CLI. |
| 8 | `def create_app() -> FastAPI:` | Define a factory, a function that creates a new application. |
| 9 | `sources = read_catalog()` | Load a snapshot once during application creation. Restart the service to read changes to the register. |
| 10 | `app = FastAPI(` | Begin configuring FastAPI. |
| 11–13 | `title="BankAssist AI \| Research sources",`<br>`version="0.1.0",`<br>`description="Candidate evidence only. No customer data, account access or policy approval.",` | Name the API, set its version and explain its limitations for the interactive documentation. |
| 14 | `)` | Finish construction. |

### Check availability

| Line | Code | What it does |
| ---: | --- | --- |
| 16 | `@app.get("/health")` | Register the next function as the handler for a GET request to /health. |
| 17 | `def health() -> dict:` | Define the handler. It closes over the list loaded on line 9. |
| 18–20 | `return {`<br>`"status": "ok",`<br>`"mode": "research",` | Begin the response and identify the service as a research tool. |
| 21 | `"registered": len(sources),` | Count all catalog entries. |
| 22 | `"pinned": sum(s.sha256 is not None for s in sources),` | Count entries with a registered digest. No local downloads are checked. |
| 23 | `}` | Finish the response dictionary. FastAPI serialises it to JSON. |

### Filter entries

| Line | Code | What it does |
| ---: | --- | --- |
| 25 | `@app.get("/v1/sources")` | Register the list endpoint. |
| 26 | `def list_sources(` | Begin the function that handles source searches. |
| 27 | `topic: Topic \| None = None, publisher: Publisher \| None = None` | Accept optional topic and publisher parameters. Their Literal types restrict the allowed choices. |
| 28 | `) -> list[Source]:` | Declare the output as a list of validated source records. |
| 29 | `"""Filter candidate sources. A digest identifies a pinned revision, not local availability."""` | Supply the endpoint description displayed in the API documentation. |
| 30–31 | `return [`<br>`src` | Start a list comprehension and specify that each result is a full source object. |
| 32 | `for src in sources` | Iterate over the catalog loaded at startup. |
| 33 | `if (topic is None or topic in src.topics)` | Permit all topics when the filter is absent. Otherwise require the topic to belong to the entry. |
| 34 | `and (publisher is None or publisher == src.publisher)` | Also require the selected publisher if supplied. Both conditions must hold. |
| 35 | `]` | Close the list. |

### Open an individual record

| Line | Code | What it does |
| ---: | --- | --- |
| 37 | `@app.get("/v1/sources/{source_id}")` | Declare a path variable. A request ending in S1 passes S1 to the function. |
| 38 | `def source_detail(source_id: str) -> Source:` | Accept that ID as a string and declare the returned model. |
| 39 | `for src in sources:` | Look through each record in order. |
| 40–41 | `if src.id == source_id:`<br>`return src` | Return immediately when the requested ID matches. |
| 42 | `raise HTTPException(status_code=404, detail="Unknown source")` | If the loop found no match, raise a 404 error instead of returning a misleading empty success. |
| 44 | `return app` | Return the configured app to the server after registering the routes. |

## Try it

With the server running locally, compare [health](http://127.0.0.1:8000/health), [RBI card sources](http://127.0.0.1:8000/v1/sources?publisher=RBI&topic=cards) and [one missing record](http://127.0.0.1:8000/v1/sources/S999). The last should return 404.

Explain why a valid health response can coexist with an empty local finder. The health handler counts catalog entries while the finder needs saved page files.

[Previous lesson](04-collection.md) · [Back to the plan](../phase-2-plan.md) · [Next lesson](06-tests.md)
