# BankAssist AI

**Business requirements and design · Local training build · 1 January 2027**

BankAssist AI is a local training platform for banking support in India. Customers can raise fictional complaints and track them in **My Complaints**. Executives review evidence and send updates. Admins manage escalations, team availability, handbook entries and analytics.

## Phase 6F · Reviewed explanations in customer chat

Customers can type their own issue. Five handbook scenarios guide the conversation. Three domestic payment scenarios also support a cited explanation after a separate admin release. The [blueprint and walkthrough](phase-6f.md) show how to enable one training example, test a mismatch and withdraw it.

## Phase 6E.5 · Faster local drafts

The [PowerShell guide](phase-6e5.md) shows how to compare full and compact Qwen requests, check PDF scan times and use either approved follow-up without waiting for inference. Run `python -m bankassist draft-quality --compare --open` for a single Hinglish ATM comparison.

## Phase 6E.4 · Compare draft quality and latency

Run `python -m bankassist draft-quality --strict --open` to compare nine wording pairs and inspect twenty withholding controls. The [PowerShell guide](phase-6e4.md) covers verified PDFs, optional Qwen trials, reviewer ratings and how to read the timing data.

## Phase 6E.3 · Prepare an evidence-based follow-up

After previewing an approved PDF, staff can draft a question in English, Hindi or Hinglish. Two highlights connect the draft to the reported issue and the domestic scope. The [review walkthrough](phase-6e3.md) covers local Qwen, the template fallback and stale approvals.

## Phase 6E.2 · Preview approved PDFs from a chat complaint

Customers can select a fictional bank when submitting a supported ATM or UPI chat complaint. Staff can inspect the matching PDF and shared conditions during review. Follow the [three-role walkthrough](phase-6e2.md).

## Phase 6E.1 · Review PDF sources

In account mode, executives propose a passage for a fictional bank and incident window. Admins independently approve, reject or retire that version for staff training. Follow the [two-account walkthrough and eligibility checks](phase-6e1.md). Customer replies remain on the fictional guides.

## Phase 6D · Evaluate multilingual chat

Run `python -m bankassist quality --strict` and open `data/local/quality/lite-all.html`. The [blueprint, results and PowerShell walkthrough](phase-6d.md) cover 300 fictional prompts, safety checks, source rankings and an optional local Qwen trial.

## Phase 6C · Ask a question before raising a complaint

Sign in as a customer to open **Support chat**. Describe a fictional issue, confirm the details and inspect the cited guidance. If you still need help, review the complaint and submit it to **My Complaints**. See the [PowerShell setup and example](phase-6c.md) and [Python walkthrough](learning/15-customer-chat.md).

## Phase 6B · Sign in with an account

Use the [account setup and three-role walkthrough](phase-6b-accounts.md). Customers register themselves. The admin invites executives. On a fresh checkout, run `py -3.12 scripts\setup.py` first.

```powershell
.\.venv\Scripts\python.exe -m bankassist accounts --init-admin localadmin --open
```

Create the admin once. Use `accounts --open` on later runs. The new sign-in page runs on port 8030. Local SQLite is the default. PostgreSQL is optional. Use invented data only.

## Phase 6A · Open the three demo workspaces

After the one-time setup with `py -3.12 scripts\setup.py`, run the following command in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist platform --open all
```

Follow the [Phase 6A walkthrough](phase-6a-platform.md) to try an ATM complaint, inspect a suggested update, reopen a ticket and review the rating. Use invented details only. Keep role links private. No live complaint is filed with a bank.

## Research tools

Start with the [business requirements](BRD.md) or open the [printable BRD](BRD.pdf). The local research tools include PDF collection, a read-only catalog API, row and FAQ preparation, visual review and BM25 keyword search. A separate [multilingual lab](phase-2b-flow.md) tests hybrid retrieval and [review drafts](phase-3-plan.md) on fictional examples. There is no live bank connection, deployed application or measured pilot result.

## Review a real source for a fictional complaint

[Phase 5C](phase-5c.md) adds multilingual incident checks, an optional ATM ranking trial and a review panel that shows the exact extracted passage with its conditions. Run `python -m bankassist policy audit --intent` in the prepared lab environment with the desk closed. The new report is `data/local/policy/intent-audit.html`.

The [Phase 6A roadmap](phase-6a-roadmap.md) explains how to connect the local catalog, intake, synthetic drafting and feedback APIs behind one application. The separate PDF tools remain for internal research.

## Measure the wait for a draft

[Phase 5B.2](phase-5b2.md) compares five separate retrieval sessions with one shared session. Start with `python -m bankassist lab benchmark-qwen --language hinglish --retrieval-only` in the lab environment. Omit `--retrieval-only` to compare local Qwen loading, prompt processing and generation with two memory settings.

## Rate the next step

[Phase 5B feedback](phase-5b.md) lets a reviewer rate each fictional reply, flag a concern and export structured feedback locally. Reopen a previous Hinglish run without model inference with `python -m bankassist lab feedback --language hinglish` in the project environment.

## Compare training drafts with Qwen

[Phase 5A](phase-5a.md) compares the original reply against a local Qwen wording choice on five fictional cases. The handbook action stays fixed. Five control cases must bypass the model. Use the existing lab environment and Ollama installation.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab qwen atm-debited --language hinglish
```

## Audit Phase 4E

Start with [Lesson 14](learning/14-ranking-trace.md) to see how an ATM question becomes a ranked citation. [Phase 4E](phase-4e.md) compares the default vocabulary with an optional trial. With the local Phase 4 index ready, run this in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist policy audit
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\audit.html }
```

Review the stress warnings before interpreting the regression scores. Independent labels are still needed.

## Compare the new evidence ranking

[Phase 4D](phase-4d.md) compares original hybrid search, product filters, multilingual ranking and an optional cross-encoder. [Lesson 13](learning/13-ranking.md) calculates why the timing FAQ moved to first place. With the Phase 4C index ready, run this in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist policy evaluate-ranking
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\ranking.html }
```

Check the **New wording** tab before interpreting the tuned regression score. This build retrieves research citations only.

## Check complaint handling and retrieval

[Phase 4C](phase-4c.md) tests 250 fictional scenarios in three languages and compares raw search with guided decisions. [Lesson 12](learning/12-evaluation.md) traces one miss and calculates the metrics. With the Phase 4 index already built, run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist policy challenge
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\challenge.html }
```

For routing checks without a model, add `--stops-only`. These results are for regression testing. Live use remains on hold.

## Start a guided complaint

Open the Executive desk using `desk --open` and choose **Intake**. Try a fictional complaint in English, Hindi or Hinglish, answer one question at a time and inspect a candidate citation. [Phase 4B setup and results](phase-4b.md) · [Lesson 11](learning/11-complaint-intake.md)

## Find evidence in a real PDF

[Phase 4 · Run the walkthrough](phase-4.md) compares keyword, vector and hybrid search over four locally verified RBI documents. The `policy` commands return citations for inspection. The Intake tab uses the same PDF index. The Review desk tab still uses the separate fictional handbook.

In PowerShell, use the virtual environment that ran the multilingual lab.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist collect
& $py -m bankassist policy build
& $py -m bankassist policy search "ATM se paise nahi nikle" --limit 1
& $py -m bankassist policy evaluate
Start-Process .\data\local\policy\evaluation.html
```

## Review a fictional case

If you have the Phase 3B lab running, open the new [Phase 3C desk](phase-3c.md) from PowerShell.

```powershell
.\.venv\Scripts\python.exe -m bankassist desk --open
```

The default browser should open the Executive session. The Reviewer link manages the fictional handbook. The [first-run instructions](phase-3c.md#launch-in-powershell) include installation and a two-tab exercise.

## Start the separate catalog locally

From the cloned repository on Windows, run the following in Command Prompt.

```bat
py scripts\setup.py --collect
.venv\Scripts\python.exe -m bankassist serve
```

Open [the API explorer](http://127.0.0.1:8000/docs). The local service lists candidate sources for review. Customer responses and live account operations are outside this milestone.

## Reading guide

| Document | What it answers |
| --- | --- |
| [Current status](../GPT.md) | What works and where should I resume? |
| [Python walkthrough](learning/08-python-in-action.md) | How do the functions, classes and libraries work together? |
| [Inside a 384-dimensional vector](learning/09-embeddings.md) | How do tokens, attention, pooling and normalization work in our model? |
| [Self-attention and cosine](learning/10-attention.md) | How do Q, K and V work, and what do the embedding model and local LLM each do? |
| [Phase 4E audit](phase-4e.md) | Did a vocabulary change help on fresh wording and how do reviewers test it? |
| [Phase 4D ranking](phase-4d.md) | Which method ranks the intended passage first on an 8 GB development laptop? |
| [Phase 4C evaluation](phase-4c.md) | Which failure cases were fixed and how do we run an independent review? |
| [Phase 4B intake](phase-4b.md) | How does a complaint become a question, referral, urgent stop or PDF review? |
| [Phase 4 PDF retrieval](phase-4.md) | Which PDF row or FAQ ranked first, and how does it vary by language? |
| [Phase 3C review desk](phase-3c.md) | How do I review and copy a reply, report a citation or withdraw an outdated rule? |
| [Phase 3B intake](phase-3b.md) | How do I change one fact, check a citation and rerun the development cases? |
| [Phase 3 plan](phase-3-plan.md) | How do we decide whether to ask, refer, show the urgent message or draft a response? |
| [Phase 2B flow](phase-2b-flow.md) | How do English, Hindi and Hinglish queries reach BM25, Qdrant and the optional reranker? |
| [PDF retrieval](retrieval.md) | How do I compare the original table, search the rows and measure the results? |
| [Development setup](development.md) | How do I install, run and test the project in VS Code? |
| [Banking document collection](collection.md) | Which documents were collected and how do I reproduce the run? |
| [Problem statement](problem.md) | What makes these cases difficult and how would we test the value? |
| [Business requirements](BRD.md) | Who uses the product, what must it do and what blocks release? |
| [Case flow](project-flow.md) | What does the executive see at each decision, including an urgent case? |
| [Architecture](architecture.md) | How do document search, policy rules, optional language generation and human review fit together? |
| [Source register](sources.md) | Which public documents support the examples and where is further review needed? |
| [Acceptance tests](acceptance-tests.md) | Which checks demonstrate expected behaviour and how will the independent evaluation work? |
| [Improvement plan](improvements.md) | What should we build, evaluate and improve first? |

## Core design decision

The system should work with the language model switched off. A reviewed template can ask a question or explain the next step. The model can improve phrasing for a routine reply. A suspected scam goes straight to the fraud reporting script.

## Project conventions

Keep project explanations in this folder. Treat the Markdown BRD as the editable master and regenerate its PDF after changes. Use relative links, stable requirement IDs and synthetic examples. Mark any new outcome as a target until an evaluation report establishes it. Do not commit secrets, customer documents, real tickets or raw account data.

## Revision history

| Version | Date | Status | Changes |
| --- | --- | --- | --- |
| 0.1 | 21 December 2026 | Draft | Defined five topics, four case outcomes, a bounded LLM role, a source register and an evaluation plan. |
