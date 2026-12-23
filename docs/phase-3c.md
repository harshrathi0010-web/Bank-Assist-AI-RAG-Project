# Phase 3C · Local review desk

**22 December 2026 · Training release only.** An executive can inspect the suggested reply and the evidence used to produce it. A second role handles reported citations and can withdraw or restore a fictional handbook row. This is a single-process simulation with five prewritten training rules and no outbound messaging.

## Launch in PowerShell

Open the project root in VS Code, using the same checkout and virtual environment as [Phase 3B](phase-3b.md). If `lab evaluate-intake` worked there, start here.

```powershell
.\.venv\Scripts\python.exe -m bankassist desk --open
```

1. Keep PowerShell running. Your default browser should open **Case review** as the Executive and load the fictional ATM example. The desk removes the private key from the address bar when the page loads.
2. If the browser stays on **Local review desk**, copy the entire **Executive** line from this run, including everything after `#`. Paste it into **Private role link or access key** and select **Open desk**. If the field is missing after an update, press Ctrl+F5. If no browser opened, go to [the local desk](http://127.0.0.1:8010/) first.
3. To try the other role, open the **Reviewer** link from the same terminal in a second tab. Keep both links private, including in screenshots. Each contains a temporary access key.
4. Select **Sign out** to close a session. Press Ctrl+C in PowerShell to stop the desk, clear its temporary data and invalidate both links. Every restart prints fresh links.

Use `desk --open reviewer` to launch the Reviewer first or `desk` to print the links without opening a browser. To change the default port, append `--port 8011` and use the address printed in the terminal.

The optional local model is used only if you select **Local LLM** under **Opening**. To install it, run `.\.venv\Scripts\python.exe -m bankassist lab setup-draft` once before launching the desk. A missing selector falls back to the standard greeting. The main retrieval setup is separate.

<details>
<summary>First run on a new Windows checkout</summary>

Use Python 3.12 and the following commands. Setup needs an internet connection for dependencies and pinned model files. Normal inference uses local files. The desk uses FastAPI and browser-native HTML, CSS and JavaScript. There is no additional Node build step.

```powershell
py -3.12 scripts\setup.py
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lab.txt
.\.venv\Scripts\python.exe -m bankassist lab setup
.\.venv\Scripts\python.exe -m bankassist desk --open
```

If search is unavailable the desk refers routine cases. Verify the setup and close other processes holding the local Qdrant index. Clarifications and urgent scripts can still run without either model. The older `serve` command starts the separate read-only research API on port 8000.

</details>

## Try the ATM case

The quote “ATM se paise nahi nikle” says nothing about authorisation or a debit. The first screen supplies simulated confirmations separately so you can see a complete draft. Change them to see when the workflow stops. The exercise date is fixed at **21 December 2026** for reproducibility.

| Try this | Expected behaviour |
| --- | --- |
| Open **View source** | Inspect ATM-01, the quoted next step, edition, dates and page 1, row 1. |
| Approve the draft | The application enables **Copy reply**. Only the proposed reply is copied. The internal notes stay in the desk. |
| Change reply language to Hindi or Hinglish | A new review is required. The handbook stays in English so you can check its scope. |
| Change the opening to **Local LLM** | SmolLM2 may choose a greeting. The step is fixed. The hint reports a selection or fallback. |
| Set **Account debited?** to Unknown and prepare again | Ask a single clarification question. No withdrawal rule is cited. |
| Set **Authorised?** to No | Show the urgent script before searching. **Urgent help** also displays the locally loaded script during an in-flight search. |
| Pick **Card · Billing date** | Refer to card support with no copyable draft. The known retrieval miss remains open separately. |
| Choose UPI, a merchant, no confirmation and an authorised debit | The merchant row UPI-02 applies to this fictional case. A person-to-person row is rejected. |
| Reject a draft | That review can no longer be approved. Prepare a new one to try again. |

The Review desk tab uses supplied choices only. The separate [Intake tab](phase-4b.md) accepts fictional training text. It cannot submit a replacement clause or approval status, or create a draft. Use synthetic data throughout. The copy control governs the application action. A browser user can still select visible text independently.

## Test a withdrawal in two tabs

1. In the Executive tab, prepare and approve an ATM-01 draft. Leave it open.
2. In the Reviewer tab, choose **Withdraw** on ATM-01 and confirm. This changes the in-memory fictional handbook revision. It expires all pending and approved guidance drafts, including drafts in other sessions.
3. Return to the Executive tab. A focus check updates a stale view. The server independently checks eligibility on approval and copy. Preparing the same case while the row is withdrawn leads to referral.
4. Restore ATM-01 in the Reviewer tab. The old approval stays invalid. Prepare a fresh case in the Executive tab.
5. Choose **Flag citation** on that new draft. Refresh the Reviewer tab to inspect the report. **Mark reviewed** closes the report without changing the rule. A flagged draft stays blocked.

## How the code works

```mermaid
flowchart TD
    A[Executive input] --> B{Urgent or unknown?}
    B -->|Urgent| C[Fixed safety script]
    B -->|Unknown| D[One question]
    B -->|Ready| E[Hybrid retrieval]
    E --> F{Eligible evidence?}
    F -->|No| G[Referral with no reply]
    F -->|Yes| H[Fixed step and optional greeting]
    C --> I[Review in browser]
    D --> I
    H --> I
    I -->|Reject or flag| J[Copy blocked]
    I -->|Approve| K{Revalidate}
    K -->|Failed| J
    K -->|Passed| L[Enable copy action]
    L -->|Edit or retire guidance| J
    L -->|Copy| M[Recheck and return reply only]
```

| File | What to study |
| --- | --- |
| [Command entry point](../bankassist/__main__.py) | The `desk` command runs the separate local app. |
| [FastAPI routes](../bankassist/desk/__init__.py) | Serve local assets, exchange a role key for a session and call the workflow. Local vector searches share a lock. |
| [Workflow](../bankassist/desk/workflow.py) | `prepare` calls the Phase 3B intake, releases the lock during inference and discards superseded results. `valid` replays deterministic checks with the stored topic and current handbook. `act` handles decisions. `publish` updates eligibility and invalidates guidance. |
| [Templates](../bankassist/desk/templates.py) | Select a fixed training question, urgent script or next step in English, Hindi or Hinglish. The local model can choose an opening only. |
| [HTML](../bankassist/desk/static/desk.html) · [CSS](../bankassist/desk/static/desk.css) · [JavaScript](../bankassist/desk/static/desk.js) | Render the side-by-side desk, send structured changes and display the review queue and activity history. |
| [Desk tests](../tests/test_desk.py) | Exercise roles, expiry, stale drafts, removed rules, unexpected fields, urgent preemption and template coverage without downloading models. |

## What was verified

The complete local suite passed 119 tests with the lab packages. The base environment passed 113 and skipped the six optional runtime checks. The existing development report still returned 54/54 expected routes. The live local browser exercise used the pinned E5 index and optional SmolLM2, checked all three reply languages, tested the two roles, verified clipboard contents, simulated source withdrawal and checked several viewport widths. Sign-in checks covered navigation in an already open tab, pasting a full terminal line, incomplete keys and blocked tab storage. This browser exercise is separate from the automated Python suite.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_desk.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m bankassist lab evaluate-intake
```

## Release decision

**Keep the desk local and synthetic.** Each process prints both reusable role links to its operator. This demonstrates server-side permissions without providing independent staff identity verification. The browser keeps a session token in tab storage when available. If storage is blocked, refreshing the page requires signing in again. Each session lasts up to 30 minutes. One current draft per session, the latest 200 activity records, open flags and handbook changes live in process memory and disappear after restart. Activity records exclude message text, credentials and customer identifiers. A copy event records application authorisation, which can precede an OS clipboard failure.

The [training handbook](demo-handbook.md) is the only source of routine instructions. The [RBI awareness leaflet](https://rbi.org.in/financialeducation/FLW2026/English/69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf#page=1) is the reference for the existing emergency script. The synthetic translations still require independent language and policy review. The demo does not publish new real policy revisions, approve real banking advice, open tickets, change accounts or send replies.

Before a pilot, complete institution-specific review, independent multilingual evaluation, staff authentication, durable review records with an approved retention policy, and access-filtered policy publication. The [acceptance plan](acceptance-tests.md) remains the release checklist.
