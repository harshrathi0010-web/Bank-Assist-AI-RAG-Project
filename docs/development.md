# Local development

[Project guide](README.md) · [Collection guide](collection.md) · [Requirements](BRD.md)

This milestone gives you a Python environment, a source register, a local PDF collection tool, page lookup and a read-only FastAPI service. Use public documents and synthetic examples only. No API keys, paid cloud services, vector database or model downloads are required.

## Windows and VS Code

Use Python 3.11, 3.12, 3.13 or 3.14 and Git. The following commands use Windows Command Prompt. Open the cloned repository, the folder containing the hidden Git directory. If you also extracted a ZIP, keep that copy separate.

### 1. Verify the clone

Open a terminal in the repository folder.

```bat
git rev-parse --show-toplevel
git remote get-url origin
git status -sb
```

Expect the root to end in `Bank-Assist-AI-RAG-Project`, the remote to point to `harshrathi0010-web/Bank-Assist-AI-RAG-Project` and the current branch to be `main`. If the root is a parent folder or Git lists unrelated files, open the inner clone first. Preserve any existing local work.

### 2. Set up the environment

```bat
git pull --ff-only origin main
py scripts\setup.py --collect
```

If the Windows Python launcher is unavailable, use `python scripts\setup.py --collect` with a supported interpreter. With multiple installations, use `py -3.12 scripts\setup.py --collect` to select Python 3.12. The first run needs internet access. The script creates or reuses this project's .venv, installs the pinned development packages there, checks dependency consistency, validates the register, runs the tests and then collects PDFs. It can be rerun. Leave out `--collect` to skip issuer downloads.

### 3. Inspect the result

```bat
.venv\Scripts\python.exe -m bankassist catalog
.venv\Scripts\python.exe -m bankassist find "cash not dispensed"
.venv\Scripts\python.exe -m bankassist serve
```

The example phrase should find S1 on PDF page 4 when the corresponding file has been collected. The excerpt is a visual check on extraction. Verify table boundaries in the PDF before drawing conclusions.

Open [interactive API docs](http://127.0.0.1:8000/docs) or [the ATM source list](http://127.0.0.1:8000/v1/sources?topic=atm). Press Ctrl+C in the terminal to stop the server. If port 8000 is busy, add `--port 8010` to the serve command and use that port in the URL.

In VS Code, use **Python: Select Interpreter** to choose the repository's .venv if it was not detected. With the Python debugger installed, the included launch configuration starts the same API. No shell activation or PowerShell execution-policy change is needed.

## macOS and Linux

```sh
python3 scripts/setup.py --collect
.venv/bin/python -m bankassist find "cash not dispensed"
.venv/bin/python -m bankassist serve
```

## Phase 2B research commands

With S1 collected, run the [retrieval lab](retrieval.md) to prepare candidate passages, review the original and extracted rows, and compare BM25 with phrase matching. These commands work independently of the API. The optional [multilingual experiment](phase-2b-flow.md) uses additional dependencies and model downloads. It runs without any banking PDFs.

## Repository structure

| Path | Purpose |
| --- | --- |
| [bankassist](../bankassist/) | Source schema, PDF collection, page preview, command-line interface and read-only API |
| [data/sources.json](../data/sources.json) | Candidate source metadata, sections and verified snapshot hashes |
| `data/local/` | Generated PDF snapshots, page records and the latest collection report. Excluded from Git. |
| [scripts/setup.py](../scripts/setup.py) | Cross-platform bootstrap using a project virtual environment |
| [tests](../tests/) | Offline tests for the register, collector, CLI and API |
| [docs](README.md) | Requirements, design, operations and evaluation plan |
| [pyproject.toml](../pyproject.toml) | Direct dependencies and tool configuration |
| [requirements-dev.txt](../requirements-dev.txt) | Resolved versions for the development environment |
| [VS Code](../.vscode/) | Interpreter, test discovery and debugging settings |

## What the local API exposes

| Route | Response |
| --- | --- |
| `GET /health` | Process status, research mode and counts of registered and pinned sources |
| `GET /v1/sources` | Register entries with optional topic and publisher filters |
| `GET /v1/sources/S1` | One source with original URL, relevant sections and scope limits |

Topics are `upi`, `atm`, `cards`, `fraud` and `kyc`. Publishers are `RBI`, `NPCI` and `SBI`. The API reads metadata only. The count of pinned sources is independent of the number actually downloaded on this machine. No customer endpoint is enabled. Keep the service on localhost.

## Quality checks

Run the following from the repository root. Use the .venv Python executable as above, or use `python` after activating .venv.

```sh
python -m pytest -q
python -m ruff check bankassist scripts tests
python -m ruff format --check bankassist scripts tests
```

The automated tests use synthetic fixtures and require no banking websites. They verify the development tools, separate from the proposed [customer-support acceptance scenarios](acceptance-tests.md).

To deliberately update dependencies, review changes to pyproject.toml and regenerate the version list with `uv pip compile pyproject.toml --extra dev --universal --python-version 3.11 --no-annotate --no-header -o requirements-dev.txt`. Rerun setup and tests in a fresh environment before committing a change.
