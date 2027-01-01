# BankAssist AI · Project status and next steps

**Updated 1 January 2027** · [Phase 6F cited chat](docs/phase-6f.md) · [Phase 6E.5 faster drafts](docs/phase-6e5.md) · [Phase 6E.4 draft evaluation](docs/phase-6e4.md) · [Phase 6E.3 review drafts](docs/phase-6e3.md) · [Phase 6E.2 staff preview](docs/phase-6e2.md) · [Phase 6E.1 source review](docs/phase-6e1.md) · [Phase 6D quality checks](docs/phase-6d.md) · [Phase 6C chat](docs/phase-6c.md) · [Phase 6B accounts](docs/phase-6b-accounts.md) · [Phase 6A platform](docs/phase-6a-platform.md) · [Phase 5C code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/3988f393d534f2966913e6968ade29d8aac2a16f) · [Phase 5B.2 code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/85f2cd57eb7a1fd09b0c0e2a648e51e078d1ffc1) · [Feedback code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/5342e900ad71450ce893375ac524c81c69534804) · [Phase 5A code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/baec8808a33234509bf514f10aa67f88c85dd1c4) · [Phase 4E code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/d9ed82ed390a3739b4e1c035e1f4ef39dc3dfe59) · [Phase 4D code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/053719489f788031c36e9876d264b14d6d77a716) · [Phase 4C code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/96523c208d02efa65460e31c115a622d8e49d9c2) · [Phase 4B code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/f705c14b2c86d05585ddbca39d5a6948b2d41586) · [Phase 4 code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/c013d29b076d43887928527da9a5eb7c79d693ae) · [Phase 3C code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/9222d8b90bfa40522f8ad20e46693352c7f2c940) · [Phase 3B code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/c3ff1d1e37babc7317dbf0451c1cd323f5348214) · [Phase 3A code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/4eeee3d727a502133951b6098d39068aae149b33) · [Hybrid lab code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/68d3633e2693425ece4d782cf90a17ab4b8cc89e) · [Keyword search code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/c6bebeab2a51282d68a94e8cb1a9e635223fdf64) · [Phase 1 code](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/54e35f033f0c33028e14ee4f0cb195f6f49f5822) · [Phase 2 plan](docs/phase-2-plan.md) · [Line-by-line lessons](docs/learning/)

[Walk through the code](#follow-one-document-from-setup-to-search) · [Find a file](#file-guide) · [Update this record](#keep-this-handoff-current)

## Where we left off

BankAssist now has a [customer portal, executive workspace and admin dashboard](docs/phase-6a-platform.md) for fictional banking complaints. All three share a complaint database. Account mode on port 8030 uses SQLite or optional PostgreSQL. The separate demo on 8020 has five fixed identities. The Phase 5C evidence review desk remains separate. Continue using public documents and invented examples only.

| Status | What to remember |
| --- | --- |
| Built in Phase 1 | Python setup, a validated source catalog, PDF collection and verification, page extraction, optional optical character recognition (OCR) for scans, literal phrase search and a local read-only catalog API. |
| Observed in the [initial collection](docs/collection.md) | 11 sources registered. Nine RBI PDFs matched their expected files and page counts. Of 41 pages, 39 had embedded text and two needed OCR and still require review. NPCI S2 and SBI S5 remain links only. |
| Phase 2A | Reproduced S1 page 4 and the original phrase finder's Hinglish miss. Follow [the Python walkthrough](docs/learning/08-python-in-action.md) for the execution order, functions, classes and practical examples. |
| Phase 2B started | [Prepare, review, search and benchmark](docs/retrieval.md) are local CLI commands. Four pinned layouts produced 14 candidate passages. S1's UPI transfer and merchant rows are separate. |
| Phase 2B lab | [Flow diagrams, setup and results](docs/phase-2b-flow.md). Multilingual E5, local Qdrant, reciprocal rank fusion and optional cross-encoding run on 15 synthetic topics. These are separate from the 14 PDF passages. |
| Embedding lesson | [Trace one sentence through E5](docs/learning/09-embeddings.md) and open the offline interactive view. Three examples have 12, 10 and 16 token rows. Each produces 384 coordinates. |
| Phase 3A | [Draft routing and plan](docs/phase-3-plan.md). Ran all ten synthetic cases locally. Five guided drafts, two questions, two referrals and one urgent route. Optional SmolLM2 chooses an opening only. |
| Attention lesson | [Self-attention, Q/K/V and cosine similarity](docs/learning/10-attention.md) includes a hand calculation and an optional offline viewer. The export checks all 12 heads in the first layer against ONNX Runtime. |
| Phase 3B started | [Structured intake](docs/phase-3b.md) checks authorisation, debit, UPI type, outcome, incident date and a fictional handbook. The exercise clock is fixed at 21 December 2026. Observed 54/54 expected routes from 18 scripted scenarios run under three language settings. Only 15 runs used retrieval. |
| Phase 3C | The [local review desk](docs/phase-3c.md) displays the draft beside its source, offers controlled editing in three languages and rechecks the evidence before approval and copy. Two local roles can exercise flagging, withdrawal and restoration. The handbook and activity history reset on restart. |
| Phase 4 started | [Real PDF retrieval and evaluation](docs/phase-4.md) indexed 14 passages as 15 E5 vectors from four verified RBI snapshots. Hybrid search ranked the intended passage first for 37/42 language versions and within five for 42/42. There are only 14 distinct cases. All 15 pre-search checks passed. |
| Filter diagnostic | With product and channel filters, 41/42 ranked first. Fourteen searches had one eligible passage. Timing vs compensation in Hindi remains unresolved. These examples informed the filters. No independent score is available. |
| Phase 4B | [Guided intake](docs/phase-4b.md) separates text clues from confirmed answers. The Executive Intake tab returns a question, referral, blocked input, fixed urgent script or an unapproved PDF citation. Scripted checks matched 42/42 complete conversations and 27/27 pre-search cases in three languages. |
| Phase 4C | [Multilingual evaluation](docs/phase-4c.md) recorded 665/750 guided decisions on the first run and 750/750 after changes. Urgent matches improved from 70/150 to 150/150 on that same set. Raw hybrid retrieval reached 235/360 first hits and 350/360 in five. Independent human review remains open. |
| Phase 4D | [CPU ranking](docs/phase-4d.md) is now the default for PDF search and controlled intake lookup. The original hybrid placed 235/360 first and the tuned ranker placed 360/360 first on the same public examples. On 48 additional phrasings it placed 39 first and 47 within five. The optional cross-encoder placed 32 first. No independent approval or real policy replies. |
| Phase 4E | [Paired audit](docs/phase-4e.md) keeps 4D as the default and evaluates an optional vocabulary trial. First hits went from 39 to 47 on 48 development versions and from 22 to 26 on 36 stress versions. Seven stress versions ranked below first, three stopped. No human assessment is claimed. |
| Phase 5A | [Local Qwen comparison](docs/phase-5a.md) adds an opt-in CLI for fixed training cases in English, Hindi and Hinglish. Qwen can select a constrained acknowledgement or the action alone. The action and handbook citation remain fixed. The real PDF and desk approval workflows remain separate. |
| Phase 5B started | [Optional training feedback](docs/phase-5b.md) separates preference from next-step helpfulness. Reopen a saved 5A report without a model call, flag issues and download the ratings locally. Broader generation and live customer feedback remain outside this exercise. |
| Phase 5B.2 | [Local performance comparison](docs/phase-5b2.md) measures E5 setup and search separately from Ollama loading, prompt processing and generation. Optional `evaluate-qwen --reuse` shares one retrieval session and requests brief Qwen retention when memory allows. Original feedback files and default release behavior are preserved. |
| Phase 5C | [Internal evidence review](docs/phase-5c.md) displays the exact PDF extract and shared conditions after guided intake. Added first-contact rules and an optional ATM intent trial. Reused stress first hits rose from 26/36 to 33/36. Three P09 versions still clarify payment type. Top-five recall remains below the engineering target. |
| Tested | Clean Linux lab on Python 3.12 passed 396 tests. The offline audit matched 750/750 guided outcomes, including 360 evidence reviews and 150 urgent routes. The separate first-turn set passed 48/48 with 21/21 urgent. Original safety misses were reproduced and added to the regression checks. A later combined browser rerun raised a telemetry alert. Confirm runtime isolation before any sensitive use. |
| Still open | The billing-cycle question in Hinglish ranked a card decline first. Five PDF layouts remain unsupported. Evidence approval, independent evaluation, production triage, policy-backed replies, live bank integrations and cloud deployment are pending. |
| Phase 6A · First release | [Run the platform](docs/phase-6a-platform.md) on `phase-6a-platform`. Local issue matching, ticket history, follow-up details, assignment, approval, escalation, feedback and administration share one FastAPI app. The optional Qwen selection runs only for eligible executive requests. |
| Phase 6B | [Registered training accounts](docs/phase-6b-accounts.md), terminal-only first admin creation, one-use executive invitations, credential changes, staff revocation, local account activity and optional PostgreSQL storage. Use the accounts command for the new UI. |
| Phase 6C | [Customer chat](docs/phase-6c.md) is the first screen for a signed-in customer on branch `phase-6c-chat`. Five fictional cases use confirmed facts, cited guidance, optional Qwen wording, feedback and a separate complaint preview. All 27 scripted checks passed in each of lite, E5 and reranked search. [Trace the code](docs/learning/15-customer-chat.md). |
| Phase 6D | [Chat quality](docs/phase-6d.md) on branch `phase-6d-evaluation` compares original wording with confirmed chat retrieval. Development improved from 180/240 to 240/240 in Lite. The first reserved run was 59/60. After one Hindi follow-up fix all 300 scripted cases passed in Lite, E5 and rerank. |
| Phase 6E.1 | [Source review](docs/phase-6e1.md) on `phase-6e1-source-review` records an executive proposal, an independent admin decision and version history for verified PDF passages. The training eligibility check is separate from customer chat. |
| Phase 6E.2 | [Staff PDF preview](docs/phase-6e2.md) on `phase-6e2-evidence-preview` connects explicitly scoped ATM and UPI chat complaints to the current approved passage. No PDF response goes to customers. |
| Phase 6E.3 | [Staff review drafts](docs/phase-6e3.md) on `phase-6e3-grounded-drafts` add two highlighted excerpts and a constrained, multilingual follow-up. The three supported rows passed 36 local combinations with Lite and E5 using fixed or simulated wording. |
| Phase 6E.4 | [Draft evaluation](docs/phase-6e4.md) on `phase-6e4-draft-evaluation` adds a shuffled comparison, local ratings export and optional Qwen timing. Verified PDF checks passed 9/9 pairs in Lite and E5. All 20 synthetic controls passed. |
| Phase 6E.5 | [Faster local drafts](docs/phase-6e5.md) on `phase-6e5-fast-drafts` adds compact Qwen choices, a template shortcut, both phrasings, verified page reuse and matched timing reports. Lite and E5 passed 9/9 pairs and 20/20 controls. |
| Phase 6F | [Customer explanations](docs/phase-6f.md) on `phase-6f-cited-chat` adds a separately revocable training release for three verified PDF rows. The existing five handbook paths remain. All 18 local checks across Lite, E5 and three response languages passed. |
| Resume here | Follow the [ATM walkthrough](docs/phase-6f.md#enable-one-training-example). Review unseen inputs, referrals and independent ratings. Target-device Qwen timings, policy-owner approval for real use, production identity, shared sessions, load testing, accessibility and deployment remain pending. |

## Sign in with a registered account

First launch in PowerShell with `.\.venv\Scripts\python.exe -m bankassist accounts --init-admin localadmin --open`. Set a unique training passphrase privately. Next time omit `--init-admin localadmin`. Review the [walkthrough](docs/phase-6b-accounts.md) to register a customer and invite an executive. Keep all examples fictional.

## Run the Phase 6A demo

In PowerShell from the repository folder with the existing virtual environment, run `.\.venv\Scripts\python.exe -m bankassist platform --open all`. Keep the three tabs open. Review the [training walkthrough](docs/phase-6a-platform.md) and run `.\.venv\Scripts\python.exe -m pytest -q tests/test_platform.py`. The portal is on port 8020. The separate desk on port 8010 still handles PDF review.

**Quick distinction.** Registered means listed. Pinned means the expected file fingerprint and page count are known. Verified means a specific run matched the file. Policy approval is a separate human decision. A fresh clone contains the catalog and code. Each computer builds its own local collection.

## Run Phase 5C

Start with the [Windows walkthrough and results](docs/phase-5c.md). The desk and CLI use the same local PDF index. Close the desk before the audit, then run `desk --open` and select **Intake** to try the two new ATM examples.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_grounding.py
& $py -m bankassist policy audit --intent
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\intent-audit.html }
```

[Intent clues](bankassist/policy/intent.py) affect the optional ranking method and can flag conflicting confirmed goals. [First-turn checks](bankassist/policy/first_turn.py) replay the [multilingual cases](evaluation/phase5c/first_turn.psv). [Evidence presentation](bankassist/policy/grounding.py) accepts only an internal match from the validated lookup. A research passage never becomes a customer reply.

## Measure Phase 5B.2

Use the existing lab environment. Stop the review desk first. The [Windows guide](docs/phase-5b2.md) covers both run orders, the full local Qwen test and feedback. This quick retrieval check needs no Ollama server.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist lab benchmark-qwen --language hinglish --retrieval-only
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\performance-retrieval-hinglish.html }
```

## Try Phase 5A

Use the existing synthetic lab index and local Ollama installation. Follow the [PowerShell guide](docs/phase-5a.md). These commands accept built-in fictional cases only.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist lab qwen atm-debited --language hinglish
& $py -m bankassist lab evaluate-qwen --language hinglish
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\qwen-hinglish.html }
```

## Run Phase 4E

The [guide](docs/phase-4e.md) covers the optional [vocabulary](bankassist/policy/trial.py), [paired scoring](bankassist/policy/audit_metrics.py), [reviewer files](bankassist/policy/ballots.py), [report](bankassist/policy/audit_report.py) and [test suite](tests/test_audit.py). Use the existing local PDF index. Run the tests without downloading models.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_ranking.py tests/test_audit.py
& $py -m bankassist policy audit
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\audit.html }
```

The measured model audit used [the initial 4E revision](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/a99d6d02fb1d37e4ce929b5d660b3e4ba36362c8). An isolated Linux rerun on 27 December with network access denied to the audit process reproduced the public scores across 444 question versions after the telemetry change. Fresh independent evaluation and verification on the target machine remain pending.

## Run Phase 4D

Use the existing Phase 4C environment and index. Close other processes using the local PDF index. The default run needs no Ollama or second model.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist policy evaluate-ranking
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\ranking.html }
```

[Search vocabulary](bankassist/policy/vocabulary.py) recognises everyday wording. [Ranking](bankassist/policy/ranking.py) orders up to ten candidates and returns five for review. The [evaluator](bankassist/policy/ranking_eval.py) compares four methods and supports an optional `--cross` pass. [Tests](tests/test_ranking.py) check eligibility, scoring, fallback and publication. The [separate diagnostic set](evaluation/phase4d/phrasing.psv) is now public and must stay out of independent evaluation. See the [guide](docs/phase-4d.md) for setup and remaining misses.

## Run Phase 4C

Use the existing study environment. The first command needs no model. The second requires the verified Phase 4 index.

```powershell
.\.venv\Scripts\python.exe -m bankassist policy challenge --stops-only
.\.venv\Scripts\python.exe -m bankassist policy challenge
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\challenge.html }
```

[Suite validation](bankassist/policy/suite.py) checks the [frozen fixtures](evaluation/phase4c/). [Replay and scoring](bankassist/policy/challenge.py) separate controlled confirmations from raw search. [Report generation](bankassist/policy/benchmark.py) publishes local HTML and JSON. [Safety rules](bankassist/policy/risk.py) and [failure tests](tests/test_challenge.py) cover the most important regressions. See the [full guide](docs/phase-4c.md) before interpreting results or using private review sheets.

## Follow a complaint through Phase 4B

After building the local PDF index below, use the Executive **Intake** tab for fictional text. To rerun the guided tests and export the offline branching lesson, use PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist policy evaluate-intake
Start-Process .\data\local\policy\intake-lesson.html
```

## Run PDF retrieval and evaluation

Use PowerShell from the project folder with the lab installed. Use only fictional questions. [Phase 4](docs/phase-4.md) explains what each command does, how to inspect a clause, and why an extraction check cannot approve policy.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist collect
& $py -m bankassist policy build
& $py -m bankassist policy search "ATM se paise nahi nikle" --limit 1
& $py -m bankassist policy evaluate
Start-Process .\data\local\policy\evaluation.html
```

## Try the separate training desk

In a PowerShell terminal at the project root, use the environment that ran Phase 3B.

```powershell
.\.venv\Scripts\python.exe -m bankassist desk --open
```

The Executive tab opens automatically. Open the Reviewer link printed by the terminal in a second tab. Keep the links private. The first ATM scenario supplies fictional authorisation and debit confirmations so you can review the full flow. [Run the two-tab exercise](docs/phase-3c.md) to see why changing a reply or withdrawing a source invalidates approval. Ctrl+C stops the server and clears temporary records.

## Follow one document from setup to search

Use Windows Command Prompt in the folder containing `scripts` and `bankassist`. Run one line at a time. The first command needs Python 3.11–3.14 and may download packages. The third uses the official source if S1 is missing locally. Each `.venv\Scripts\python.exe` command uses our project's own Python without a separate activation step.

```bat
py scripts\setup.py
.venv\Scripts\python.exe -m bankassist catalog
.venv\Scripts\python.exe -m bankassist collect --source S1
.venv\Scripts\python.exe -m bankassist find "cash not dispensed"
.venv\Scripts\python.exe -m bankassist serve
```

1. **Set up the project.** [scripts/setup.py](scripts/setup.py) locates the project root, creates or reuses `.venv`, checks Python, installs the pinned packages, runs `pip check`, validates the catalog and runs pytest. The `run()` helper uses `check=True`, so a failed command stops setup. Add `--collect` to setup only when you want it to collect the whole catalog after the tests.
2. **Choose a command.** Python's `-m bankassist` loads the package and runs [`bankassist/__main__.py`](bankassist/__main__.py). It reads the command and options, then calls the relevant function. [`bankassist/__init__.py`](bankassist/__init__.py) marks the package and contains only a description.
3. **Read the register.** `catalog` calls `read_catalog()` in [bankassist/catalog.py](bankassist/catalog.py). Pydantic checks the fields in [data/sources.json](data/sources.json), including issuer, allowed HTTPS host, topics, IDs, duplicates and file details. S1 is a five-page RBI document. The catalog command lists sources without downloading PDFs.
4. **Collect S1.** `collect --source S1` selects only that ID. In [bankassist/collection.py](bankassist/collection.py), `collect()` loops over the selected sources and records failures. For each pinned source, `collect_one()` reuses a cached file or downloads it. `verify()` checks the size, PDF header and SHA-256 fingerprint. `extract()` checks encryption and page count, then uses pypdf to read each page. Link-only records are skipped during a full run.
5. **Inspect the output.** Look for one verified document and five pages in the S1 run. If collection fails, inspect `data/local/last-run.json` before searching. The report covers the latest run only. A changed fingerprint means the downloaded file differs from the expected version and needs review.
6. **Find the words.** `find` calls `page_matches()` in [bankassist/preview.py](bankassist/preview.py). It scans available pages for the registered versions, ignoring letter case and extra spaces. Look for `S1 p.4` and an excerpt. Try `"ATM se paise nahi nikle"` next. Equivalent meaning alone cannot produce a literal match.
7. **Inspect the catalog separately.** `serve` starts Uvicorn on the local computer. [bankassist/api.py](bankassist/api.py) uses FastAPI to show counts at `/health`, filter the register at `/v1/sources` and show one record at `/v1/sources/S1`. Open `http://127.0.0.1:8000/docs` and stop the server with Ctrl+C. The API reads the register even if no PDFs have been collected. There is no search or chat endpoint.

### Files produced locally

Inside `data/local/S1/<sha256>/`, the long folder name identifies one exact file revision.

| File | When to open it |
| --- | --- |
| `original.pdf` | Check the source layout, headings and column boundaries. |
| `pages-native.jsonl` | Inspect one JSON record per page. Each stores source ID, fingerprint, page number, method, text and review status. A page without embedded text is flagged `needs_ocr`. |
| `pages-ocr.jsonl` | Optional output of `collect --ocr`. Poppler renders empty-text pages and Tesseract reads their text. Review `ocr_unreviewed` pages visually. Use `find "KYC" --ocr` to search this separate output. |

Keep the raw files local. The [collection guide](docs/collection.md) explains offline runs, refreshing a source and handling failures.

## Phase 2 · From a page hit to the correct passage

**PDF research commands.** After setup and collecting S1, use the following Windows commands. The [retrieval guide](docs/retrieval.md) includes the four-source benchmark and explains how to inspect a full passage.

```bat
.venv\Scripts\python.exe -m bankassist prepare
.venv\Scripts\python.exe -m bankassist review
start "" "data\local\review.html"
.venv\Scripts\python.exe -m bankassist search "UPI merchant confirmation" --limit 1
```

| Synthetic example | Observed CLI outcome |
| --- | --- |
| A UPI transfer to a sister | S1 page 4, row 4(a) ranked first. |
| Shop payment without confirmation | S1 page 4, row 4(b) ranked first. |
| “UPI se paise kat gaye” | Insufficient evidence. No row selected. |
| “ATM se paise nahi nikle” | Missed by the PDF keyword method. The separate synthetic hybrid lab ranks ATM-01 first. |

**Try the synthetic experiment.** See the [Windows setup and walkthrough](docs/phase-2b-flow.md) for the optional install and model download. Run these from the current project root after setup.

```bat
.venv\Scripts\python.exe -m bankassist lab search "ATM se paise nahi nikle"
.venv\Scripts\python.exe -m bankassist lab evaluate
```

Default to hybrid ranking in the lab. The reranker was slower and reduced correct first hits from 30 to 28 on the development set and from 14 to 13 on the challenge set. It is available as a comparison with `--rerank`. Keep the PDF search unchanged until evidence has been reviewed.

**Study the ATM example in PowerShell.** Run these from the same environment. The export contains only built-in examples.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab explain --html
Start-Process .\data\local\lab\embedding.html
.\.venv\Scripts\python.exe -m bankassist lab draft atm
.\.venv\Scripts\python.exe -m bankassist lab draft atm-debited
.\.venv\Scripts\python.exe -m bankassist lab draft billing
```

A search hit cannot confirm an account debit. Compare the first two draft cases to see why that changes the next question. The billing miss now triggers a referral. No real policy has been approved. See [Phase 3A](docs/phase-3-plan.md) for optional local wording and the outcomes of all ten scenarios.

### Run the Phase 3B exercise

Use the same PowerShell environment as the lab. The first command prints an invented attention example. Compare the two ATM runs to see when the debit confirmation is needed. The last command writes the scripted evaluation report locally.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab attention
.\.venv\Scripts\python.exe -m bankassist lab intake atm --authorised yes --language hinglish
.\.venv\Scripts\python.exe -m bankassist lab intake atm --authorised yes --debit yes --incident 2026-12-15 --language hinglish
.\.venv\Scripts\python.exe -m bankassist lab evaluate-intake
```

In the lab, E5 embeds fictional passages and queries. The Phase 4 CLI uses the cached model with its own local index of RBI passages. The optional local SmolLM2 model scores two greetings only when a guide passes all checks and you supply `--llm`. See [the walkthrough](docs/phase-3b.md) for setup, the actual role checks and known limitations.

## File guide

The [Phase 3C code map](docs/phase-3c.md#how-the-code-works) covers the local FastAPI desk, the browser interface, multilingual templates, role checks and tests. The read-only catalog API remains separate.

The [walkthrough](#follow-one-document-from-setup-to-search) covers the Python code and source register. Use these tables to locate the remaining files.

| Multilingual lab | Responsibility |
| --- | --- |
| [Optional packages](requirements-lab.txt) · [lab commands](bankassist/lab/__init__.py) | Install and run setup, search and evaluation separately from the PDF tools. |
| [fixtures.py](bankassist/lab/fixtures.py) · [models.py](bankassist/lab/models.py) | Define invented passages and load revision-pinned CPU models. |
| [index.py](bankassist/lab/index.py) · [ranking.py](bankassist/lab/ranking.py) | Check index metadata, query Qdrant, combine rankings and compare reranking. |
| [attention.py](bankassist/lab/attention.py) · [attention.html](bankassist/lab/attention.html) | Compute Q/K/V and export the real first-layer lesson. |
| [intake.py](bankassist/lab/intake.py) · [evidence.py](bankassist/lab/evidence.py) | Validate the form and select a fictional [handbook](docs/demo-handbook.md) row. |
| [intake_eval.py](bankassist/lab/intake_eval.py) · [test_intake.py](tests/test_intake.py) | Run scripted route and evidence checks and test failure cases. |
| [lesson.py](bankassist/lab/lesson.py) · [lesson.html](bankassist/lab/lesson.html) | Inspect token values, means and coordinates. Export a standalone visual lesson. |
| [draft.py](bankassist/lab/draft.py) · [wording.py](bankassist/lab/wording.py) | Check fictional cases against synthetic rules and optionally score two greetings locally. |
| [test_draft.py](tests/test_draft.py) | Verify urgency, critical missing facts, mismatch referrals and wording fallback. |
| [evaluate.py](bankassist/lab/evaluate.py) | Run two disjoint sets of example questions and save a local comparison by language. |
| [test_lab.py](tests/test_lab.py) · [test_lab_runtime.py](tests/test_lab_runtime.py) | Test ranking, guard behaviour, file verification, model inputs and local database filtering. |

| New Phase 2B files | Responsibility |
| --- | --- |
| [research.py](bankassist/research.py) | Registers and runs the new commands. |
| [layouts.py](bankassist/layouts.py) · [passages.py](bankassist/passages.py) | Read table and FAQ boundaries, validate native input and save candidate passages with citations. |
| [review.py](bankassist/review.py) · [review.html](bankassist/review.html) | Create the local PDF, extraction and row comparison. |
| [search.py](bankassist/search.py) · [benchmark.py](bankassist/benchmark.py) | Rank passages and compare against literal matching on ten development examples. |
| [test_passages.py](tests/test_passages.py) · [test_search.py](tests/test_search.py) | Exercise the parsers, input changes, HTML escaping, scoring and CLI behaviour offline. |

<details>
<summary><strong>Setup, tools and tests</strong> · Expand for configuration and test files</summary>

| File | What it contains and when to use it |
| --- | --- |
| [pyproject.toml](pyproject.toml) | Project metadata, compatible Python and dependency ranges, pytest paths and Ruff style rules. Check it when changing project requirements. |
| [requirements-dev.txt](requirements-dev.txt) | Exact package versions installed by setup for a repeatable development environment. |
| [.vscode/settings.json](.vscode/settings.json) | Points VS Code at the virtual environment and enables pytest discovery under `tests/`. |
| [.vscode/launch.json](.vscode/launch.json) | Launches `bankassist serve` in the debugger. Use it to step through an API call. |
| [.gitignore](.gitignore) | Keeps local environments, secrets, logs and downloaded data out of normal Git staging. Makes an exception for the source register. |
| [.gitattributes](.gitattributes) | Standardises text line endings across systems and treats PDF files as binary. |
| [tests/test_catalog.py](tests/test_catalog.py) | Checks topic coverage and rejects malformed, duplicate or mislabelled source records. |
| [tests/test_collection.py](tests/test_collection.py) | Uses test PDFs and simulated downloads to check caching, file changes, OCR, search and failures. |
| [tests/test_api.py](tests/test_api.py) | Checks API routes, filters, errors and command-line arguments. |
| [.github/workflows/checks.yml](.github/workflows/checks.yml) | GitHub Actions runs setup, tests and Ruff checks on Windows and Ubuntu without collecting live banking PDFs. |

</details>

<details>
<summary><strong>Project documents and teaching files</strong> · Expand to find a specific topic</summary>

| Document | What it answers |
| --- | --- |
| [README.md](docs/README.md) | Where do I start and how do the guides fit together? |
| [problem.md](docs/problem.md) | Why do similar complaints need different evidence? |
| [BRD.md](docs/BRD.md) · [BRD.pdf](docs/BRD.pdf) | What are the business requirements, boundaries and targets? Edit the Markdown master and use the PDF for sharing. |
| [architecture.md](docs/architecture.md) | How should retrieval, review and optional drafting fit together in the proposed system? |
| [project-flow.md](docs/project-flow.md) | What should an executive do from the initial complaint to handoff or reviewed reply? |
| [sources.md](docs/sources.md) | Which candidate documents need policy review and what evidence is still missing? |
| [development.md](docs/development.md) | How do I set up Python, start the API and run checks on my OS? |
| [collection.md](docs/collection.md) | Which downloads succeeded, what was skipped and how can I reproduce the run? |
| [acceptance-tests.md](docs/acceptance-tests.md) | Which customer scenarios should the future system pass? These are separate from pytest. |
| [improvements.md](docs/improvements.md) | Which gaps and experiments should we prioritise? |
| [phase-2-plan.md](docs/phase-2-plan.md) | What are the 12 learning and development sessions, Git recovery steps and success criteria? |
| [01-setup.md](docs/learning/01-setup.md) | How does the setup script choose Python and run other programs? |
| [02-commands.md](docs/learning/02-commands.md) | How does Python dispatch a command? |
| [03-catalog.md](docs/learning/03-catalog.md) | How do the source validation rules work? |
| [04-collection.md](docs/learning/04-collection.md) | How do PDF bytes become page records? |
| [05-preview-api.md](docs/learning/05-preview-api.md) | How do the phrase finder and API read different inputs? |
| [06-tests.md](docs/learning/06-tests.md) | How do tests simulate failure without relying on a live website? |
| [07-tooling.md](docs/learning/07-tooling.md) | How do dependencies, Git, VS Code and automated checks work together? |

</details>

## Keep this handoff current

At each milestone, update the date, code revision, measured results, unresolved decisions and **Resume here** entry in this file. Link to detailed evidence in `docs/`. Keep planned features separate from observed results. This is a manually maintained record.

| Date | Change |
| --- | --- |
| 21 Dec 2026 | Defined the [requirements](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/ab7d0b8ed9bf60261cb4c661ca3785fabb139d6c) and [project design](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/fbcd5e853b10f8bc913f3e29e5d0bca9e3e9cb35). |
| 21 Dec 2026 | Added the [Python tools](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/0f6fb3a54b17bde556035aeb19d1d4f7212ec707) and [automated checks](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/54e35f033f0c33028e14ee4f0cb195f6f49f5822). |
| 21 Dec 2026 | Added the [Phase 2 plan and seven lessons](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/c5f87e798a7ab80a0f05606ad713c28e571eab6a), followed by this project handoff. |
| 21 Dec 2026 | Reproduced Phase 1, added the [Python exercise](docs/learning/08-python-in-action.md) and built the [first Phase 2B search tools](docs/retrieval.md). |
| 21 Dec 2026 | Built the [multilingual lab](docs/phase-2b-flow.md) and repeated the synthetic experiment from an empty cache. Reranking remains optional. |
| 21 Dec 2026 | Added the [384-coordinate lesson](docs/learning/09-embeddings.md) and the [Phase 3A review prototype](docs/phase-3-plan.md). Local hybrid first hits stayed at 30/30 and 14/15. |
| 22 Dec 2026 | Added the [attention walkthrough](docs/learning/10-attention.md), [structured intake](docs/phase-3b.md), synthetic evidence controls and the development report. |
| 22 Dec 2026 | Built the [Phase 3C training desk](docs/phase-3c.md). Ran the real-model browser exercise and tested invalidation after a source was withdrawn or removed. |
| 23 Dec 2026 | [Started Phase 4](docs/phase-4.md) with PDF search, local extraction checks, payment channel filters and offline scoring. The previous [desk launch fix](docs/phase-3c.md) added automatic opening and manual sign-in. |
| 23 Dec 2026 | Added [guided intake](docs/phase-4b.md), tested eligibility, urgent preemption and expiry, and published [Lesson 11](docs/learning/11-complaint-intake.md). The scripted conversation check and unfiltered search benchmark remain separate. |
| 24 Dec 2026 | Completed the [Phase 4C regression harness](docs/phase-4c.md), real PDF run, multilingual incident handling, private review workflow and [evaluation lesson](docs/learning/12-evaluation.md). An independent pilot decision is still pending. |
| 24 Dec 2026 | Shipped [Phase 4D](docs/phase-4d.md) ranking, the paired dashboard, separate phrasing diagnostics and [Lesson 13](docs/learning/13-ranking.md). Replayed the PDF benchmark, controlled intake and browser checks. |
| 26 Dec 2026 | Added [Phase 4E](docs/phase-4e.md), optional score traces, a separate vocabulary trial, protected review workflow, public stress questions, report, ONNX telemetry opt-out and [Lesson 14](docs/learning/14-ranking-trace.md). |
| 27 Dec 2026 | Added [Phase 5A](docs/phase-5a.md) with the loopback-only Ollama client, a locked action, fallback behavior, three-language comparison and simulated transport checks. |
| 27 Dec 2026 | Added [post-use feedback](docs/phase-5b.md), offline report reopening and local export. |
| 27 Dec 2026 | Added [Phase 5B.2](docs/phase-5b2.md) with paired retrieval and Qwen timings, host memory sampling, opt-in session reuse and separate feedback reports. |
| 27 Dec 2026 | Added [Phase 5C](docs/phase-5c.md) safety, retrieval and evidence checks, and planned [Phase 6A](docs/phase-6a-roadmap.md) unified backend work. |
| 27 Dec 2026 | Built and exercised the [Phase 6A complaint platform](docs/phase-6a-platform.md), including three workspaces, five fictional identities and 46 new automated checks. |
| 28 Dec 2026 | Added [Phase 6B accounts](docs/phase-6b-accounts.md) with a separate data store, account tests, staff invitation and session controls, and browser checks on the SQLite backend. |
| 28 Dec 2026 | Added [Phase 6C](docs/phase-6c.md) with multilingual customer intake, topic search, evidence checks, privacy controls, feedback and explicit ticket creation. Verified browser workflows and local E5 and cross-encoder retrieval. Qwen transport tested with simulated replies. |
| 29 Dec 2026 | Added [Phase 6D](docs/phase-6d.md), a multilingual regression benchmark, clearer ATM intake, source agreement checks, timing measurements and an offline dashboard. Live Qwen acceptance remains unverified here. |
| 31 Dec 2026 | Added [Phase 6E.1](docs/phase-6e1.md) with staff review, verified local PDF downloads, eligibility checks and persistent decision history. No document was released for customer answers. |
| 31 Dec 2026 | Added [Phase 6E.2](docs/phase-6e2.md) with optional fictional bank selection at handoff and staff-only PDF retrieval. Browser checks covered Lite, E5 and retirement in a disposable training database. |
| 31 Dec 2026 | Added [Phase 6E.3](docs/phase-6e3.md) with optional constrained Qwen selection, a deterministic fallback and post-generation access and evidence checks. Drafts stay in the staff dialog. |
| 31 Dec 2026 | Added [Phase 6E.4](docs/phase-6e4.md) with offline draft comparisons, controls and separate latency measurements. Live Ollama was unavailable during development. |
| 1 Jan 2027 | Added [Phase 6E.5](docs/phase-6e5.md). Verified repeated PDF checks and exercised manual, simulated model and offline paths. Live Qwen comparisons remain pending. |
| 1 Jan 2027 | Added [Phase 6F](docs/phase-6f.md). Verified training-only customer summaries, separate admin release, revocation and opt-in PDF checks. The underlying staff drafts remain private. |
