# Phase 4B · Guided complaint intake

**23 December 2026 · Local training release.** An executive can type a fictional complaint, clarify one fact at a time, and inspect a candidate PDF citation. Even a correct search hit leaves the customer draft empty. No bank account, ticketing service or delivery channel is connected.

[Interactive exercise and Python lesson](learning/11-complaint-intake.md) · [Retrieval benchmark](phase-4.md) · [Test plan](acceptance-tests.md)

**Follow-up** · [Phase 4C](phase-4c.md) tests new multilingual complaints, tracks missed urgent cases and compares raw search with guided intake. [Phase 5C](phase-5c.md) adds first-turn safety checks and displays the matching PDF text and shared conditions for internal review.

## Why we built it

“UPI se paise kat gaye” identifies a product and suggests that money was debited. It leaves the destination, authorisation, reported outcome and transaction scope unresolved. A similarity score cannot supply those facts. The executive confirms them before BankAssist searches.

A second problem surfaced in Phase 4. In the Hindi ATM timing example D12, retrieval ranked a compensation FAQ above the intended recredit timing FAQ. Intake now asks which issue the executive needs to research. A timing request can show S9 Q20 if that passage appears among the eligible results. If only Q21 appears, BankAssist refers the case. The original unfiltered benchmark is still available to measure the underlying search limitation.

## Start on Windows

In the existing study checkout, stop the previous server with Ctrl+C. Use its PowerShell terminal. Keep a separate copy of any unsaved personal notes before pulling. If Git reports local conflicts, stop and inspect them with `git status --short`.

```powershell
git pull --ff-only origin main
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist desk --open
```

Choose **Intake** in the Executive tab. The Reviewer tab has no intake permission. If the tab is missing after updating, check the project folder and restart the server, then use Ctrl+F5. [Desk launch help](phase-3c.md#launch-in-powershell) covers the private role links.

If you have already built the Phase 4 index, reuse it. On a fresh checkout follow the [setup instructions](phase-4.md#run-the-first-implementation) before exercising the evidence path. For an existing lab without a PDF index, run the commands below in a second PowerShell terminal while the desk is idle.

```powershell
$py = ".\.venv\Scripts\python.exe"
'S1','S3','S8','S9' | ForEach-Object { & $py -m bankassist collect --source $_ }
& $py -m bankassist policy build
& $py -m bankassist policy evaluate-intake
Start-Process .\data\local\policy\intake-lesson.html
```

Use `collect --offline` for a complete local cache. Stop if verification fails. A successful run writes a new lesson. An interrupted evaluation can leave the previous files on disk.

## Try five scenarios

| Choose in Intake | Action | What to inspect |
| --- | --- | --- |
| UPI · Missing payment type | Choose a person, confirm authorisation, no credit, debit, domestic and 15 Dec 2026. Repeat for a merchant with no confirmation. | Compare the S1 page 4 row and shared instructions on page 3. |
| ATM · Recredit timing | Confirm the withdrawal was authorised, no cash came out, the question is about timing, the account was debited and the transaction was domestic. Use 15 Dec 2026. | The Hindi example points to Q20. The compensation example has a separate outcome. |
| Card · Two charges | Confirm recognition and whether both charges were posted. | Refer to card disputes. No automatic refund or reversal statement. |
| KYC · Address change | Confirm the individual update type. | Inspect S8 Q24. A separate acknowledgement question uses Q26. The project cannot approve KYC. |
| Fraud · Suspicious KYC link | Start intake or press **Urgent help** manually. | The fixed local message interrupts retrieval. The example retains the product for follow-up. No report is filed. |

**Change last answer** removes the most recent confirmation and recalculates the next question. Editing the complaint, language or PDF selection starts over. Leaving Intake clears the form. The desk's separate **Review desk** tab still uses fictional examples. Its approve and copy controls never accept these research results.

## Decision flow

```mermaid
flowchart TD
    A[Complaint and current confirmations] --> B{Urgent risk?}
    B -->|Yes| C[Fixed safety message]
    B -->|No| D{Sensitive or unsafe input?}
    D -->|Yes| E[Block and clear]
    D -->|No| F{Facts and scope}
    F -->|Missing| G[Ask one question]
    G -->|Executive answers| A
    F -->|Unsupported or conflicting| H[Refer to a specialist]
    F -->|Confirmed| I[Search by controlled intent]
    I --> J{Compatible source retrieved?}
    J -->|No or unavailable| H
    J -->|Yes| K[Show candidate and context]
```

| Response route | Contract |
| --- | --- |
| `urgent` | Prioritise a manual override, denied authorisation or recognised risk. Show the fixed training script and its [RBI source](https://rbi.org.in/financialeducation/FLW2026/English/69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf#page=1). No embedding or LLM call. |
| `blocked` | Reject a detected secret, unsafe instruction or empty message. The intake screen clears rejected text. |
| `clarify` | Return a single translated question and selectable answers. The exercise date must be a valid calendar date on or before 21 December 2026. |
| `refer` | Give a reason and a suggested team. An unknown fact, conflicting answers, unsupported scope or unavailable evidence cannot produce an instruction. |
| `evidence_review` | A candidate matched the confirmed intent. Show issuer, edition, locator, extraction state, PDF and context links. No draft or approval. |

### Data and failure boundaries

- Only fictional text, up to 500 characters, is allowed in the exercise. The browser sends the original message and controlled answers to the local process on every turn. The app stores no complaint in session storage, server tickets, URLs or activity history. Browser extensions, shell history, external logging and the operator's machine are outside this guarantee.
- Text clues and operator confirmations are distinct. The training date is fixed for reproducibility. The application does not verify a bank's effective dates or actual account facts.
- Only an allowed intent such as `upi-person` crosses into [PDF lookup](../bankassist/policy/lookup.py). It selects a fixed search phrase. The encoder never receives the typed message. Search filters out withdrawn extractions. **Checked extractions only** additionally excludes unchecked rows and may leave no evidence.
- A busy local index, missing model or verification failure results in referral. When help is requested, the browser can display the safety text already loaded with the workspace. The server rechecks session expiry and superseded requests before returning a result.
- `POST /api/intake` is local and Executive-only. Request fields are `text`, `language`, `facts`, `urgent` and `checked_only`. [Pydantic models](../bankassist/policy/complaints.py) define allowed keys. Malformed requests receive a generic validation response. The endpoint cannot create, approve or send a draft.

## Measured checks

| Test | Observed result |
| --- | --- |
| Full Python 3.12 environment | 192 passed |
| Base Python 3.12 environment | 184 passed, eight optional runtime checks skipped |
| Guided dialogues | 14 scripted scenarios × three languages. 42/42 reached the expected source and locator using supplied answers. |
| Pre-search controls | Nine scripted scenarios × three languages. 27/27 reached the expected stopping point without retrieval. |
| Earlier research benchmark | Unfiltered hybrid first hits remained 37/42. With the original query filters they remained 41/42. |
| Earlier training desk | 54/54 scripted routes retained. Local browser checks covered both roles, correction, urgent preemption, the Q20 example, two UPI paths across the lesson and desk, and small screens. |

`policy evaluate-intake` writes case IDs, question fields, expected locators, observed IDs, routes and reasons to `data/local/policy/intake.json`. The lesson is a recorded branch exercise, independent of any later document withdrawals. A failed match or stop check makes the evaluation return a nonzero exit status.

The guided experiment reuses the public development questions with known operator answers. It replaces the awareness-only example with a KYC no-change case. It evaluates a rules-based procedure with a known locator compatibility table. The three translations of each example are related. This exercise cannot estimate generalisation or establish a production safety rate.

## What still blocks a pilot

The language and privacy rules are examples and can miss unusual wording, personal information or mixed intent. Official sources and translations need independent review. Choose the institution, establish staff identity and authorisation, approve publication and retention rules, and validate applicability against incident dates. Test unseen complaints, load, recovery and failure monitoring before any live pilot. The [independent evaluation plan](acceptance-tests.md) remains open.
