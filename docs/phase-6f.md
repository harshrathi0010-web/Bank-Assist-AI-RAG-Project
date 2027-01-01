# Phase 6F · A cited explanation in customer chat

**1 January 2027 · Local training only**

## Blueprint

A customer can describe a fictional incident in their own words. The examples are shortcuts. A customer who has already answered the intake questions should be able to understand why a particular case fits and what to check before opening a complaint.

1. Preserve the existing urgent, clarification and referral paths. Continue to search the fictional handbook only after confirmation.
2. Let an administrator review the exact English, Hindi and Hinglish explanations for an independently approved passage. Customer visibility starts off. Bind permission to that approval, the exact passage and the exact wording.
3. Offer the customer a voluntary source check on the relevant guided answers. The server uses the confirmed facts and selected fictional bank. A customer never supplies a source, a search prompt or an answer.
4. Filter for current releases in scope before hybrid search. Require the intended row in both retrieval methods and first in the combined result. Recheck access, source bytes, version and release after retrieval.
5. Show a short explanation with a page citation. Separate the practice follow-up from what the source establishes. Withhold the explanation if any check fails. Keep feedback and complaint handoff independent.
6. Test withdrawal, conflicting updates, expired reviews, wrong scope, access controls and both search modes before sharing the branch.

## Coverage

| Reported issue | Customer path | Optional citation |
| --- | --- | --- |
| ATM debit with no cash | Confirm debit and absence of cash | S1, row 1(a) |
| UPI transfer to a person | Confirm debit and missing credit | S1, row 4(a) |
| UPI purchase at a shop | Confirm debit and missing merchant confirmation | S1, row 4(b) |
| Declined shop card payment without a debit | Fictional handbook | None |
| KYC address change | Fictional handbook | None |
| Suspected fraud or denied authorisation | Urgent help | None |
| Other, ambiguous or unsupported requests | Clarify or refer to staff | None |

All three PDF paths also require confirmed authorisation, a domestic transaction and an eligible training date. The app has no connection to live accounts or payment systems. The cited publication is a historical training example. No deadline, liability decision or compensation amount is calculated.


## Try it on Windows

Save your changes and stop the existing server with Ctrl+C. From PowerShell in the project directory, run

```powershell
git status --short
git fetch origin
git switch phase-6f-cited-chat
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist accounts --open
```

This uses Lite search. A working 6E.5 installation needs no extra packages or database reset. Keep the terminal running. To use your prepared E5 index, stop the server and run `& $py -m bankassist accounts --chat-search e5 --open`. You can add `--qwen` for the existing guide wording selector. The PDF explanation requires no model call.

### Enable one training example

1. In **Source review**, find `S1:1(a)`. If the source is missing, see the [collection and verification steps](phase-6e1.md#try-it-in-powershell). You need the verified original and native extraction.
2. As an **executive**, check the PDF and shared conditions. For the exercise, propose Training bank A, incidents from 2026-01-01 through 2026-12-21, and a future UTC review deadline. If there is already a current approval with these details, skip the proposal.
3. As an **admin**, independently review the proposal, then select **Approve for training**. This permission covers staff only. In **Customer explanation**, open **Review all three languages**. Read the summary, follow-up and citation. If appropriate, check the acknowledgement and select **Enable in training chat**. An admin can use **Stop showing in chat** to revoke this release without affecting staff review.
4. As a **customer**, open **Support chat**. Type “Cash machine debited my account but no cash came out”. Choose yesterday in the training calendar, confirm that you tried the withdrawal and that it was domestic, then check the displayed facts before confirming.
5. Below the guide, find **Why does this fit?** Select **Training bank A**. Check for row 1(a), page 4, scope page 3 and the separate practice follow-up. No complaint has been created. Choose **Raise complaint** and confirm only if you want a training ticket.
6. For a negative test, choose **Training bank B** on the same guided answer before submitting a complaint. It should withhold the citation. Repeat with bank A after the admin stops the release. If the guide remains active you can still give feedback or request staff review.

The check is optional. The bank you select for a source check stays separate from any bank you later choose when submitting a complaint. An already displayed explanation clears when the tab is hidden, the conversation is redrawn, or 60 seconds pass. Withdrawal applies to subsequent checks and the final check on an in-flight request. Previously displayed text cannot be recalled.

## Follow one response through the code

- [Chat UI](../bankassist/platform/static/chat.js) submits an authenticated `POST /v1/chat/source` with the session ID, chat version and training bank.
- [Chat routes](../bankassist/conversation/routes.py) verifies ownership, current handbook citation, confirmed dialogue and version. No transaction spans PDF parsing or ranking. A newer turn, a new session, logout or escalation invalidates a pending request.
- [Source review](../bankassist/platform/source_routes.py) exposes a separate admin decision at `POST /v1/source-reviews/release`. An append-only event records approval sequence, change number, wording fingerprint, actor and time. Approving a later version never inherits publication rights.
- [Customer sources](../bankassist/platform/customer_sources.py) pins three exact passage fingerprints and the public copy. [Retrieval](../bankassist/platform/evidence_preview.py) checks the target against keyword and vector results. Only the short reviewed text and citation leave the server. No raw passage, private staff draft or internal decision history is included.
- A change to a source, shared condition, parser output or wording needs review. Inspect any mismatch against the original document before updating pins. Never auto-accept a new fingerprint. New topics also need a verified source, explicit intake facts, allowed answers, evaluation cases and human review.

## Reproduce the checks

The offline HTTP tests use temporary accounts and synthetic passages. Run them without a server.

```powershell
& $py -m pytest -q tests/test_accounts.py -k "customer_source and not local_pdfs"
```

For a local integration test, stop other processes using the E5 index. Use a verified S1 collection and your prepared local E5 model. These tests create temporary training decisions in a disposable test database. They never enable a release in your regular accounts database.

```powershell
$env:BANKASSIST_TEST_SOURCES = "1"
try {
    & $py -m pytest -q tests/test_accounts.py -k customer_source_local_pdfs
} finally {
    Remove-Item Env:BANKASSIST_TEST_SOURCES
}
```

Both local integration tests passed during development. Each exercised three rows in three response languages with the real local files, for 18 cited responses total. The browser check exercised separate staff and customer decisions, withdrawal, mobile and desktop layout, complaint handoff and a simulated Qwen guide selection. Neither this exercise nor the earlier dashboard scores measure open-ended accuracy on real bank traffic.

## Next decision

Before expanding coverage, test unseen phrasing and review which cases are referred unnecessarily. Use fictional or independently approved, de-identified examples. Live banking use would also require authorised current content, bank integrations, identity controls and operational review.
