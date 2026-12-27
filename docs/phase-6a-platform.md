# Phase 6A · BankAssist complaint platform

**27 December 2026 · Local training only.** Use invented examples. A complaint stays on this computer. The app cannot contact a bank, file a dispute, block a card or move money.

A customer used to see a staff review desk with a prefilled scenario. Now the customer owns a ticket. The customer, assigned executive and admin work from the same case history. A suggestion is private to the executive until they choose **Approve & send**. Sending creates an update inside the local portal.

## Start on Windows

Run this in PowerShell in the repository folder. Save unsaved edits in your editor first. If `git status` reports local edits, keep those changes separate before switching branches. A new worktree is also an option.

```powershell
git status --short
git fetch origin
git switch phase-6a-platform
.\.venv\Scripts\python.exe -m bankassist platform --open all
```

On a fresh clone, run `py -3.12 scripts\setup.py` first to create the virtual environment. On Linux use `python3 scripts/setup.py` and `.venv/bin/python -m bankassist platform --open all`. The base environment is sufficient. No model download, PDF index or separate database server is required.

Use the three tabs or open the full private links printed in the terminal. Going directly to `http://127.0.0.1:8020/` opens the sign-in screen. Paste a complete private link there if needed. Keep the terminal open and keep the links out of screenshots. The second customer and executive links are in the terminal for testing. A session lasts an hour. Restarting generates fresh links. Stop with Ctrl+C. Use `--port 8021` if 8020 is busy. The old `desk --open` still runs on 8010.

## Walk through one complaint

1. In **Customer portal → My Complaints**, select **Hinglish**, type `ATM se paise nahi nikle` and press the arrow. Choose **No cash dispensed**. The question alone creates no record. For a direct submission, choose **Raise complaint**.
2. Enter **15 December 2026**. Select **Yes** for authorisation and debit, tick **This was a domestic transaction** and submit. The date range belongs to the fictional handbook snapshot. Leave a fact unknown to try **Add details** later.
3. Read the `BA-…` reference, assigned executive and timeline. Return to **My Complaints** and search the reference. On a fresh database Maya Singh receives the first normal case. Later assignments depend on availability and workload.
4. In the assigned executive's **My queue**, refresh, open that ticket and select **Start review → Review AI suggestion**. Read the suggested wording and the ATM-01 evidence. **Discard** leaves the customer's timeline unchanged. **Approve & send** posts the reviewed wording. Standard status updates are also available in English.
5. Choose **Propose resolution**. An update saying only that review is in progress is insufficient. The customer can **Confirm & close**, **Reopen** or give a rating. An unresolved case can be escalated. Reopening clears its earlier rating from the current analytics.
6. Try **Reopen → Escalate** before closing. In **Admin dashboard → Escalations** assign the ticket to Kabir Shah. Use the second executive link. Check the same reference on the customer timeline. Complete another review, close the ticket and check the rating in **Analytics**.

Use **Refresh** after an action in another tab. When a ticket changes while you are reviewing it, reload the latest version before trying again.

## Decisions the app makes

| Situation | Result |
| --- | --- |
| A customer asks for help | The existing safety checks run first. Character trigram TF-IDF ranks matching fictional issues. Explicit clues distinguish partial cash from no cash. The customer confirms the choice. |
| A customer submits a normal ticket | The least busy active executive receives it. If nobody is active it stays open without an assignee until an admin assigns it. |
| Suspected fraud or authorisation marked No | The portal shows fixed urgent guidance. A submitted case enters the escalation queue unassigned. Urgent cases bypass wording generation. |
| A detail was unknown | The owner can supply missing details on an active non-urgent case. A new review is required. A newly reported unauthorised transaction goes directly to priority review. |
| An executive requests a suggestion | A fixed training query is checked with BM25 and local character similarity, fused by the lab ranking code. The confirmed facts, expected top source and active handbook revision must match. Missing evidence leads to referral. |
| An admin withdraws a source | Its suggestions cannot be sent. Restoring it increments its revision. Prepare a fresh suggestion. The five example documents have fixed text. |
| An admin pauses an executive | Current work goes to Escalations. The executive loses access while paused. Resuming enables future assignments. |
| A user retries a request | A form UUID deduplicates identical submissions per customer. Each change checks a version inside a SQLite write transaction. A stale change returns HTTP 409. |

The assistant offers bounded questions and choices in English, Hindi and Hinglish. The interface and standard updates are English. Chat text is processed in memory and discarded. Store only fictional, structured complaint details. Customers see their own cases, assigned executives see their cases, and admins see all cases. Issue labels and handbook material are fixed in this version.

## Optional local Qwen

Start without Qwen on an 8 GB laptop. For a separate test with Ollama running and `qwen2.5:3b` already installed, stop the server and run the following.

```powershell
.\.venv\Scripts\python.exe -m bankassist platform --open all --qwen
```

An eligible executive request can ask the local Ollama service to choose a permitted opening. It receives fixed wording, language and a fictional topic. The action stays locked. No raw chat, reference, customer name, incident date or account data enters the prompt. One model call can run at a time. An unavailable model or an invalid choice triggers **Template fallback**. Try **Urgent help** in another tab during a slow call. No external model service is used by the app.

## Trace the implementation

| File | Responsibility |
| --- | --- |
| [CLI](../bankassist/__main__.py) | Reads the command, optional role, port and Qwen flag. |
| [FastAPI app](../bankassist/platform/__init__.py) | Binds to loopback, opens role links, validates requests, checks sessions and ties pending suggestions to one case version and session. |
| [Assistant](../bankassist/platform/assistance.py) | Screens input, ranks categories, checks handbook evidence and constrains optional wording. |
| [SQLite store](../bankassist/platform/store.py) | Enforces ownership, workload assignment, transitions and event history. |
| [Page](../bankassist/platform/static/index.html), [JavaScript](../bankassist/platform/static/app.js), [styles](../bankassist/platform/static/app.css), [illustration](../bankassist/platform/static/art.svg) | Render all three workspaces, call the API and show errors. |
| [Tests](../tests/test_platform.py) | Exercise the API against disposable databases, including simultaneous edits and model failure. |

## Local API and checks

| Method and path | Use |
| --- | --- |
| `GET /health/live` | Check whether the training process is running. |
| `POST /v1/login` and `POST /v1/logout` | Exchange a private role key for a session or end the session. |
| `GET /v1/workspace` | Retrieve role-filtered tickets and controls. |
| `POST /v1/assist` | Ask the customer assistant for choices. |
| `POST /v1/complaints` | Create a ticket with a unique submission UUID. |
| `GET /v1/complaints/{ref}` | Read facts and timeline. |
| `POST /v1/complaints/{ref}/details` | Complete unknown fields and invalidate the old review. |
| `POST /v1/complaints/{ref}/suggest` | Prepare a suggestion for the assigned executive. |
| `POST /v1/complaints/{ref}/actions` | Start, assign, update, escalate, resolve, reopen, close or rate. |
| `POST /v1/admin/{team or documents}/{id}` | Change availability with the current setting version. |

Requests use bearer credentials. Use JSON for POST requests. The login key and session tokens are separate. The API hides inaccessible cases with HTTP 404. Check an expired session with a fresh link, a permissions error with the correct role and a conflict with **Refresh**.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_platform.py
.\.venv\Scripts\python.exe -m pytest -q
```

Try the second customer link and look for the first customer's reference. It should be absent. Withdraw ATM-01 after preparing a draft and try approving it. The server should reject it. Restart the app and confirm the ticket survives.

## Limits and next work

Data lives in `data/local/platform/training.sqlite3` in this checkout. Git ignores it. The same local demo identity can see its earlier cases after restart. Anyone with a role link can act as that demo account. Use one local server and never expose it publicly. The Phase 5C PDF review desk remains separate. No unapproved PDF becomes a customer reply.

The [integration roadmap](phase-6a-roadmap.md) tracks the remaining work. Before any pilot, plan real identity and access controls, approved document publication, protected storage and audit logs, independent evaluation, monitoring, retention and recovery. Containerization and hosting alone do not satisfy these requirements.
