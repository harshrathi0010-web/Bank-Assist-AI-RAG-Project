# Phase 6E.2 · From a confirmed chat to staff PDF evidence

**31 December 2026 · Local training only**

A customer can now opt into a staff PDF check when submitting a supported chat complaint. The assigned executive or an admin can inspect the approved passage while the complaint is in review. The preview has no send action. The five fictional customer guides and the existing executive suggestions stay separate.

## Try it in Windows PowerShell

Save open files, preserve any local edits and stop the previous accounts server with Ctrl+C. From the project directory run

```powershell
git status --short
git fetch origin
git switch phase-6e2-evidence-preview
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist accounts --open
```

Keep the terminal running. Use separate tabs or sign out between roles. The default Lite search needs no new dependencies. If you have already completed the [E5 setup](phase-6c.md), you can instead run `& $py -m bankassist accounts --chat-search e5 --open`. Use one server at a time. The staff feature needs the verified local PDFs and native pages. It does not require a separate PDF vector index, a model download or Qwen.

1. **Executive and admin** — Follow [the Phase 6E.1 exercise](phase-6e1.md) for `S1:1(a)`. For this fictional test use Training bank A, an incident window of 2026-01-01 through 2026-12-21 and a review deadline in the future. Confirm the source shows **Approved**. Leave any real uncertainty for review.
2. **Customer** — Start a new Support chat. Try “ATM se paise nahi nikle lekin paise kat gaye”. Choose yesterday on the training calendar, confirm you initiated the withdrawal, and confirm it was domestic. Confirm the summary. The customer sees the existing fictional ATM guide.
3. **Customer** — Open the complaint review from the chat. Select **Training bank A** under **Fictional bank (optional)** and submit. Skipping this field creates an ordinary complaint. An old ticket cannot be opted in retroactively.
4. **Assigned executive** — Open the ticket from **My queue** and choose **Start review**. If it has no assignee, have the admin assign an active executive first. Select **Preview PDF evidence**. Check the specific passage on page 4, its shared conditions on page 3 and the approved version. Expand **How this matched** for the two component ranks and the exact fingerprints.
5. **Negative check** — Repeat with Training bank B. Expect **Evidence withheld**. On a disposable training approval, retiring the approval also blocks the next preview for A. Retirement requires a new proposal and approval to reverse. Closing the dialog leaves the ticket unchanged.

## Coverage

| Confirmed chat issue | Required payment facts | Compatible source |
| --- | --- | --- |
| ATM dispensed no cash | Authorised, debited, domestic, dated | S1 row 1(a) |
| UPI transfer to a person who received no credit | Same, person channel | S1 row 4(a) |
| UPI merchant payment without confirmation | Same, merchant channel | S1 row 4(b) |

The training calendar ends on 21 December 2026. **Yesterday** in this exercise means 20 December 2026. The review expiry uses today's UTC date. The customer chooses the fictional bank explicitly. Card declines without a debit, KYC changes without an incident date, uncertain payments and urgent cases stay outside this workflow. There is no automatic substitution of a nearby row.

## What happens inside Python

- [Chat handoff](../bankassist/conversation/routes.py) checks the [confirmed facts](../bankassist/conversation/query_builder.py) and explicit submission before saving a scope. [Ticket storage](../bankassist/platform/store.py) adds one optional `chat_evidence_scope` record with ticket reference and fictional bank in the same transaction. No raw messages, PDF extracts, preview results or conversation IDs go into that table. Existing databases gain the table at startup.
- [Staff preview](../bankassist/platform/evidence_preview.py) accepts `POST /v1/complaints/{ref}/evidence` with only `{"version": 2}` for a ticket at version 2. The server authenticates the staff session, verifies assignment, status and ticket version and reads the stored facts. An admin can inspect an assigned ticket in review. Customers cannot use the endpoint.
- [Source eligibility](../bankassist/platform/source_registry.py) checks the registered PDF, extraction revision, current approval, review expiry, bank and incident window. The channel and topic narrow the eligible set before ranking. A blocked target stops the search.
- [PDF ranking](../bankassist/policy/ranking.py) uses a fixed query from the confirmed issue. BM25 combines with character trigrams in Lite or E5 cosine similarity in E5 mode. Only eligible passages are scored. The small set is searched in memory. E5 reuses the chat encoder with one passage at a time. The optional chat reranker does not rerank staff PDFs. No customer text is sent to the encoder, and no PDF goes to Qwen or the fictional index.
- The expected source must appear in both component rankings and rank first after fusion. The server rechecks the files, decision sequence, scope and ticket access after ranking. A changed approval or stale ticket cancels the result. The evidence text comes directly from the verified passage. No generated answer or approval token is returned.
- The [read-only preview](../bankassist/platform/static/sources.js) is a snapshot. It closes after one minute or on leaving the tab. Reopen it for current eligibility. There is no live push to revoke a passage already visible on screen.

## Repeat the checks

```powershell
& $py -m pytest -q tests/test_evidence_preview.py tests/test_accounts.py
& $py -m bankassist quality --strict
```

The first command exercises the new retrieval and access checks. The second covers the previous 300 fictional conversations. Use the browser exercise above to verify a particular local PDF collection. This phase does not certify a source for public use or determine any actual bank entitlement.
