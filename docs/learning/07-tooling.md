# 07 · Project settings, packages and GitHub checks

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

The project has two dependency files for different jobs. The project configuration lists the packages we chose and the range of acceptable versions. The development requirements file records a concrete set of versions, including supporting packages.

When reading the ignore rules below, remember that ignored means Git normally omits matching untracked paths. It does not keep a secret safe if someone explicitly publishes it or tracks it earlier.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [pyproject.toml](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/pyproject.toml)

### Project identity and packages

| Line | Code | What it does |
| ---: | --- | --- |
| 1–4 | `[project]`<br>`name = "bankassist-ai"`<br>`version = "0.1.0"`<br>`description = "Banking support research corpus and local review API"` | Start the project section and give the project its name, version and purpose. |
| 5 | `requires-python = ">=3.11,<3.15"` | Allow Python 3.11 through 3.14. |
| 6 | `dependencies = [` | Open the direct runtime dependency list. |
| 7 | `"fastapi>=0.120,<1",` | Use FastAPI to declare routes. |
| 8 | `"pydantic>=2.10,<3",` | Use Pydantic to validate inputs and outputs. |
| 9 | `"pypdf>=6.4,<7",` | Read PDF text with pypdf. |
| 10 | `"uvicorn>=0.32,<1",` | Serve the application with Uvicorn. |
| 11 | `]` | Finish the list. |
| 13–14 | `[project.optional-dependencies]`<br>`dev = ["pytest>=8,<10", "httpx>=0.28,<1", "ruff>=0.14,<1"]` | Group test and style tools under the optional dev dependencies. |
| 16–17 | `[tool.uv]`<br>`package = false` | Tell uv to treat this as a project run from its folder without building an installable distribution. |
| 19–21 | `[tool.ruff]`<br>`line-length = 100`<br>`target-version = "py311"` | Configure the formatter's preferred line length and oldest Python target. |
| 23–24 | `[tool.ruff.lint]`<br>`select = ["E4", "E7", "E9", "F", "I", "B", "UP"]` | Select lint checks for common mistakes, imports, questionable patterns and modern syntax. |
| 26–28 | `[tool.pytest.ini_options]`<br>`testpaths = ["tests"]`<br>`addopts = "-ra"` | Point pytest at the tests directory and ask for a summary of outcomes other than passes. |

## [requirements-dev.txt](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/requirements-dev.txt)

### Exact versions installed by setup

| Line | Code | What it does |
| ---: | --- | --- |
| 1–2 | `annotated-doc==0.0.7`<br>`annotated-types==0.8.0` | Support documentation metadata and constraints on annotated values. |
| 3 | `anyio==4.16.0` | Support asynchronous operations across compatible backends. |
| 4 | `certifi==2026.11.20` | Supply a trusted certificate bundle for libraries using it. |
| 5 | `click==8.5.1` | Provide command-line utilities used by dependencies. |
| 6 | `colorama==0.4.6 ; sys_platform == 'win32'` | Install the Windows-specific console colour helper only when the platform marker matches. |
| 7 | `fastapi==0.168.3` | Pin the web framework. |
| 8 | `h11==0.16.0` | Handle HTTP/1.1 protocol details. |
| 9 | `httpcore==1.0.9` | Supply the lower-level HTTP transport used by HTTPX. |
| 10 | `httpx==0.29.0` | Pin the HTTP client used in API tests. |
| 11 | `idna==3.22` | Handle international domain names. |
| 12 | `iniconfig==2.3.1` | Read INI-style configuration for test tools. |
| 13 | `opentelemetry-api==1.46.2` | Provide a tracing interface for dependencies. Its presence alone does not enable monitoring. |
| 14 | `packaging==26.4` | Parse Python versions and package requirements. |
| 15 | `pluggy==1.7.0` | Supply pytest's plugin mechanisms. |
| 16–17 | `pydantic==2.14.4`<br>`pydantic-core==2.50.5` | Pin the validation library and its core engine. |
| 18 | `pygments==2.21.0` | Provide code highlighting used by developer tools. |
| 19 | `pypdf==6.21.4` | Pin the PDF library used by collection and tests. |
| 20 | `pytest==9.2.0` | Pin the automated test runner. |
| 21 | `ruff==0.17.8` | Pin the linter and formatter. |
| 22 | `starlette==1.11.2` | Supply the web framework layer used by FastAPI. |
| 23–24 | `typing-extensions==4.16.0`<br>`typing-inspection==0.4.5` | Support and inspect Python type annotations. |
| 25 | `uvicorn==0.58.0` | Pin the web server used by the serve command. |

## [.gitignore](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/.gitignore)

### Keep project outputs and credentials local

| Line | Code | What it does |
| ---: | --- | --- |
| 1–3 | `# Python and editors`<br>`.venv*/`<br>`venv/` | Exclude virtual environment directories. They can be rebuilt from the version list. |
| 4–5 | `__pycache__/`<br>`*.py[cod]` | Ignore caches and compiled Python artifacts. |
| 6–8 | `*.egg-info/`<br>`build/`<br>`dist/` | Ignore package metadata and build output. |
| 9–11 | `.pytest_cache/`<br>`.ruff_cache/`<br>`.mypy_cache/` | Ignore the test, lint and type-check caches. |
| 12–13 | `.coverage*`<br>`htmlcov/` | Ignore coverage data and HTML coverage reports. |
| 14–15 | `.idea/`<br>`.vscode/*` | Exclude IDE settings by default. |
| 16–17 | `!.vscode/settings.json`<br>`!.vscode/launch.json` | Allow the two shared VS Code configuration files back into Git. An exclamation mark reverses an earlier match. |
| 18–19 | `.DS_Store`<br>`Thumbs.db` | Ignore operating-system folder metadata. |
| 21–23 | `# Secrets and local configuration`<br>`.env`<br>`.env.*` | Ignore environment configuration and named variants. |
| 24 | `!.env.example` | Allow a sample settings file. Only placeholders belong in it. |
| 25–29 | `*.pem`<br>`*.key`<br>`*.p12`<br>`credentials*.json`<br>`secrets/` | Ignore common private key, certificate and credential file paths. |
| 31–32 | `# Only the reviewed source manifest belongs under data in Git.`<br>`data/*` | Exclude generated data under the data directory. |
| 33 | `!data/sources.json` | Permit the reviewed metadata filename to be tracked. |
| 34–38 | `.local/`<br>`*.sqlite*`<br>`*.db`<br>`*.log`<br>`*.zip` | Ignore local storage, database files, logs and ZIP archives. |

## [.gitattributes](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/.gitattributes)

### Make files portable

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `* text=auto eol=lf` | Detect text and use line-feed endings by default. |
| 2 | `*.cmd text eol=crlf` | Use Windows line endings for command scripts. |
| 3 | `*.pdf binary` | Handle PDF bytes as binary to avoid text conversions. |

## [.vscode/settings.json](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/.vscode/settings.json)

### Interpreter and tests

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `{` | Open the JSON settings object. |
| 2 | `"python.defaultInterpreterPath": "${workspaceFolder}/.venv",` | Suggest the workspace virtual environment for Python. An existing interpreter choice may need to be changed manually. |
| 3 | `"python.testing.pytestEnabled": true,` | Enable pytest discovery. |
| 4 | `"python.testing.pytestArgs": ["tests"],` | Point discovery at the tests folder. |
| 5 | `"python.testing.unittestEnabled": false` | Turn off the separate unittest discovery path. |
| 6 | `}` | Close the JSON object. |

## [.vscode/launch.json](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/.vscode/launch.json)

### Start the debugger

| Line | Code | What it does |
| ---: | --- | --- |
| 1–4 | `{`<br>`"version": "0.2.0",`<br>`"configurations": [`<br>`{` | Open the debug configuration file, declare its schema version and start a list containing one profile. |
| 5 | `"name": "BankAssist local review API",` | Give the profile its name in the debugger. |
| 6 | `"type": "debugpy",` | Choose the debugpy Python debugger. |
| 7 | `"request": "launch",` | Start a process using this configuration. |
| 8 | `"module": "bankassist",` | Run the bankassist package as a module. |
| 9 | `"args": ["serve"],` | Supply the serve subcommand. |
| 10 | `"cwd": "${workspaceFolder}",` | Set the project folder as the current working directory. |
| 11 | `"console": "integratedTerminal"` | Show server messages in the editor's terminal. |
| 12–14 | `}`<br>`]`<br>`}` | Close the profile, the list and the file. |

## [.github/workflows/checks.yml](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/.github/workflows/checks.yml)

### Decide when to run

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `name: Project checks` | Give the workflow a recognisable name in GitHub Actions. |
| 2–4 | `on:`<br>`push:`<br>`branches: [main]` | Start checks after a push to main. |
| 5 | `pull_request:` | Also run the configured pull request checks. |
| 6 | `workflow_dispatch:` | Allow manual runs. |
| 8–9 | `permissions:`<br>`contents: read` | Give the job token read access to repository contents. |
| 11–12 | `jobs:`<br>`test:` | Define a job with the identifier test. |
| 13 | `name: ${{ matrix.os }} / Python ${{ matrix.python }}` | Include the operating system and Python version in the job name. |
| 14 | `runs-on: ${{ matrix.os }}` | Use the matching runner from the matrix below. |
| 15 | `timeout-minutes: 10` | Limit each job to ten minutes. |
| 16–17 | `strategy:`<br>`fail-fast: false` | Continue other matrix jobs when one fails so the results show all affected systems. |
| 18–19 | `matrix:`<br>`include:` | List the platform combinations explicitly. |
| 20–21 | `- os: ubuntu-latest`<br>`python: "3.11"` | Run Ubuntu with Python 3.11. |
| 22–23 | `- os: windows-latest`<br>`python: "3.12"` | Run Windows with Python 3.12. |
| 24–25 | `- os: ubuntu-latest`<br>`python: "3.14"` | Run Ubuntu with Python 3.14. |

### Run the checks

| Line | Code | What it does |
| ---: | --- | --- |
| 26 | `steps:` | Start the ordered list of steps. |
| 27 | `- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1` | Check out the source at a fixed revision of the checkout action. The long value identifies the action code. |
| 28–29 | `with:`<br>`persist-credentials: false` | Avoid leaving the checkout credential in the local Git configuration. |
| 30 | `- uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0` | Set up the Python runtime with a pinned action. |
| 31–32 | `with:`<br>`python-version: ${{ matrix.python }}` | Select the Python version from the current matrix row. |
| 33–34 | `cache: pip`<br>`cache-dependency-path: requirements-dev.txt` | Cache pip downloads using the dependency file as an input to the cache key. |
| 35 | `- run: python scripts/setup.py` | Install and test through the same setup script used in development. Omitting the collect switch keeps live banking websites out of these checks. |
| 36 | `- name: Check style` | Name the style check. |
| 37 | `shell: bash` | Use Bash for the following commands, including on the Windows runner. |
| 38 | `run: \|` | Start a multiline shell step. |
| 39 | `PY=.venv/bin/python` | Default to the environment's Linux interpreter. |
| 40 | `if [[ "$RUNNER_OS" == "Windows" ]]; then PY=.venv/Scripts/python.exe; fi` | On Windows choose the executable under Scripts. |
| 41 | `"$PY" -m ruff check bankassist scripts tests` | Run Ruff's lint checks on the application, setup and tests. |
| 42 | `"$PY" -m ruff format --check bankassist scripts tests` | Verify formatting without modifying the source. |

## Try it

Which tracked file tells the Windows debugger what to start? Which file chooses the Python versions for GitHub Actions? Look at the launch profile and workflow matrix above.

**Final check** — Explain the difference between copying a ZIP into a folder, editing an existing working tree, and opening a separate Git worktree. Only the last option gives you an additional checkout sharing Git history while keeping its own working files and index.

[Previous lesson](06-tests.md) · [Back to the plan](../phase-2-plan.md)
