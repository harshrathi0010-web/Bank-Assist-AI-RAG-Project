# 02 · How Python chooses a command

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

Run the package with `python -m bankassist catalog` using the project interpreter. Python locates the package, loads its initialisation file and executes the command module. Think of the first word after the package name as a choice between four tools.

The tables follow source order. To trace the catalog call, jump from line 84 to 10, then from 27 to 29, 43 and 44. For collection, the first two tests fail and execution reaches line 66.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [bankassist/__init__.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/__init__.py)

### Package entry

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Local research tools for the BankAssist AI pilot."""` | A short description of the package. This file leaves installation, downloads and server startup to explicit commands. |

## [bankassist/__main__.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/bankassist/__main__.py)

### Describe the available commands

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Command-line entry point for a local BankAssist workspace."""` | Give the command-line tool a description for its help screen. |
| 3 | `import argparse` | Read command names, switches and arguments. |
| 4 | `import json` | Turn the collection totals into JSON for the terminal. |
| 5 | `import sys` | Access standard output and pass the result back to the operating system. |
| 7 | `from .catalog import read_catalog` | Import the register reader from a module in the same package. The leading dot means relative import. |
| 10 | `def main(argv: list[str] \| None = None) -> int:` | Define a function that accepts an optional list of words. Tests can pass a list directly. The return type is an integer exit code. |
| 11 | `parser = argparse.ArgumentParser(description=__doc__)` | Use the module description as help text. |
| 12 | `commands = parser.add_subparsers(dest="command", required=True)` | Require a subcommand. Store its name in the command attribute. |
| 13 | `commands.add_parser("catalog", help="Validate and list all candidate sources offline")` | Define catalog, which lists the entries without fetching PDFs. |
| 14 | `ingest = commands.add_parser("collect", help="Check pinned PDFs and extract pages locally")` | Define collect and retain its parser to add options that apply only to collection. |
| 15 | `mode = ingest.add_mutually_exclusive_group()` | Create a group in which at most one switch may be present. |
| 16 | `mode.add_argument("--offline", action="store_true", help="Use only the local PDF cache")` | Offline means use existing local files only. |
| 17 | `mode.add_argument("--refresh", action="store_true", help="Recheck issuer copies against hashes")` | Refresh requests another copy even if a local one exists. The parser forbids combining it with offline. |
| 18–20 | `ingest.add_argument(`<br>`"--ocr", action="store_true", help="Use pdftoppm and tesseract on empty pages"`<br>`)` | Add an optional OCR switch to read pages that have no embedded text. |
| 21 | `ingest.add_argument("--source", help="Process one registered source, e.g. S1")` | Allow selection of one registered ID. It cannot be an arbitrary download address. |
| 22 | `preview = commands.add_parser("find", help="Find a phrase in extracted research pages")` | Define the find command for looking inside saved page records. |
| 23 | `preview.add_argument("phrase")` | Require a phrase. In the shell, put a multiword phrase in quotes. |
| 24 | `preview.add_argument("--ocr", action="store_true", help="Read the separate OCR run")` | For find, the OCR switch selects a set of saved results. It does not start OCR. |
| 25 | `api = commands.add_parser("serve", help="Start a loopback-only catalog API")` | Register the command that starts the API. |
| 26 | `api.add_argument("--port", type=int, default=8000)` | Convert the port to an integer and use 8000 when omitted. |
| 27 | `args = parser.parse_args(argv)` | Parse the supplied list or the actual terminal arguments. An invalid command stops here. |

### Branch one · Serve

| Line | Code | What it does |
| ---: | --- | --- |
| 29 | `if args.command == "serve":` | Only enter this block for serve. |
| 30 | `import uvicorn` | Import the server when it is needed. |
| 32–33 | `if not 1 <= args.port <= 65535:`<br>`parser.error("Port must be between 1 and 65535")` | Check the numeric range after the parser has checked the type. Stop with a usage message for a bad port. |
| 34 | `uvicorn.run(` | Begin the server call. It normally keeps control until stopped. |
| 35 | `"bankassist.api:create_app",` | Supply the module and the function that creates the FastAPI application. |
| 36 | `factory=True,` | Ask Uvicorn to call that function to obtain the app. |
| 37 | `host="127.0.0.1",` | Listen on the local machine's loopback interface. |
| 38 | `port=args.port,` | Pass the port chosen earlier. |
| 39 | `access_log=False,` | Switch off Uvicorn access logs. Other application errors may still be logged. |
| 40 | `)` | Finish the server call. |
| 41 | `return 0` | Report success when control returns normally. |

### Branch two · List sources

| Line | Code | What it does |
| ---: | --- | --- |
| 43 | `sources = read_catalog()` | Read and validate the full catalog. It is shared by the remaining commands. |
| 44 | `if args.command == "catalog":` | Check for the catalog option. |
| 45 | `for source in sources:` | Handle one Source object per loop. |
| 46 | `state = "pinned" if source.sha256 else "reference only"` | A registered digest makes a version pinned. The file could still be absent locally. |
| 47 | `print(f"{source.id:4} {source.publisher:5} {state:15} {source.title}")` | Print ID, publisher and status in aligned columns, followed by the title. The colon inside an f-string field specifies its format. |
| 48 | `return 0` | Exit successfully after printing all entries. |

### Branch three · Inspect a phrase

| Line | Code | What it does |
| ---: | --- | --- |
| 50 | `if args.command == "find":` | Check whether the chosen operation is find. |
| 51 | `from .preview import page_matches` | Import the generator that reads local pages. |
| 53–54 | `if not args.phrase.strip():`<br>`parser.error("Provide a non-empty phrase")` | Reject an empty phrase or a phrase made only of whitespace. |
| 55–56 | `if hasattr(sys.stdout, "reconfigure"):`<br>`sys.stdout.reconfigure(errors="replace")` | Where supported, substitute a replacement character for output the console cannot display. The original page file stays unchanged. |
| 57 | `print("Unreviewed local excerpts only. This is not customer advice.")` | Display a warning that the extracts are for review. |
| 58 | `hits = 0` | Begin with zero matches. |
| 59 | `for hit in page_matches(sources, args.phrase, ocr=args.ocr):` | Ask the generator for one matching page at a time. Forward the choice of OCR files. |
| 60 | `print(f"{hit['id']} p.{hit['page']} [{hit['method']}] {hit['excerpt']}")` | Show the source, PDF page number, extraction method and short extract. |
| 61 | `hits += 1` | Count the page just printed. |
| 62–63 | `if not hits:`<br>`print("No matching local pages. Check the collection report or run collect first.")` | If the counter stayed at zero, explain that the files may be absent or the words may differ. |
| 64 | `return 0` | A search with zero results still ran successfully. |

### Branch four · Collect

| Line | Code | What it does |
| ---: | --- | --- |
| 66 | `from .collection import collect` | The previous commands all returned. Import the remaining operation. |
| 68 | `if args.source:` | Check whether a particular source was requested. |
| 69 | `sources = tuple(s for s in sources if s.id == args.source)` | Keep only entries whose ID matches exactly, preserving the tuple type. |
| 70–71 | `if not sources:`<br>`parser.error("Unknown source ID. Run 'python -m bankassist catalog'.")` | Stop with a helpful message when the ID is missing. |
| 72 | `result = collect(sources, offline=args.offline, refresh=args.refresh, ocr=args.ocr)` | Call the collector with the selected sources and three switches. |
| 73 | `for row in result["sources"]:` | Visit each individual result inside the report. |
| 74 | `print(row["id"], row["status"], row.get("error", ""))` | Print the ID and outcome. A successful entry usually has no error field, so use empty text. |
| 75 | `for flag in ("needs_ocr", "ocr_unreviewed"):` | Check two separate lists of pages. One needs OCR and the other needs human review. |
| 76–77 | `if row.get(flag):`<br>`print(f"    {flag} on pages {row[flag]}")` | Print the page numbers only if the list contains entries. |
| 78 | `print(json.dumps({k: result[k] for k in ("verified", "references", "failed", "pages")}))` | Select four totals with a dictionary comprehension and display them as JSON. |
| 79 | `print("Research only. See data/local/last-run.json for this run.")` | Show the report location. |
| 80 | `return 1 if result["failed"] else 0` | Return an error code for any failed source. A reference-only entry is an intentional skip. |
| 83–84 | `if __name__ == "__main__":`<br>`sys.exit(main())` | Start the program when invoked as a module and pass the return value to the shell. |

## Try it

Predict what `python -m bankassist collect --offline --refresh` will do before any source is read. The two options share one mutually exclusive group. Parsing fails at line 27.

Next, trace `python -m bankassist catalog`. Explain why no code from the collection module needs to run.

[Previous lesson](01-setup.md) · [Back to the plan](../phase-2-plan.md) · [Next lesson](03-catalog.md)
