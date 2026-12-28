# Phase 6A · Complaint platform and backend integration

**Updated 27 December 2026** · The [first three-role platform](phase-6a-platform.md) is available on `phase-6a-platform`. The original desk integration plan below is retained for future work. Its proposed endpoints and acceptance checks are separate from the working [platform API](phase-6a-platform.md#local-api-and-checks).

## Delivered and next

- [x] Customer intake, a private complaint history, follow-up facts, escalation, reopening and feedback.
- [x] Executive assignment, evidence-linked suggestions, optional restricted Qwen wording and explicit posting of reviewed updates.
- [x] Admin controls for two training executives and five fixed documents, escalation handling and basic analytics.
- [x] Local SQLite history, session isolation, retry safeguards and checks for obsolete updates.
- [ ] Connect the Phase 5C research workflow to an internal role after validating the contracts below. Keep candidate PDFs separate from customer wording.
- [x] Added [Phase 6B local accounts](phase-6b-accounts.md) and invitation-based executive access.
- [ ] Design verified identity, approved document workflows and protected persistent storage before any network-accessible pilot.

## Original desk integration plan

An executive opens one local web app, enters a fictional complaint and confirms missing facts. The same server handles the next turn, retrieves eligible evidence and returns a result the screen can display. An urgent report still works while search is busy. A policy reviewer can inspect the exact passage and conditions. A candidate PDF cannot be turned into an approved reply. The current browser desk should work throughout migration.

Today [the catalog API](../bankassist/api.py) and [the desk](../bankassist/desk/__init__.py) run separately. The [policy engine](../bankassist/policy/complaints.py) handles fictional text. The [training workflow](../bankassist/desk/workflow.py) uses the fictional handbook. [Qwen](../bankassist/lab/qwen.py) and [feedback](phase-5b.md) live in the lab. Combining their entry points must preserve the differences in what they are allowed to do.

## Implementation order

| Task | Code and decisions | Completion check |
| --- | --- | --- |
| 6A.1 · Freeze the contract | Record existing routes and add HTTP tests around `/api/intake` and `/v1/sources`. Define strict Pydantic request and response models in `bankassist/service/contracts.py`. Use the existing `Complaint` and `Facts` field constraints. | Tests cover all five intake outcomes in English, Hindi and Hinglish. A forged citation, role, review note or approval is rejected without echoing the submitted payload. |
| 6A.2 · Compose FastAPI | Use one application factory with injected catalog, intake, training and session services. Extract routers from the existing app factories. Mount the desk assets on the same origin. Keep the current launch commands and paths as compatibility wrappers. | A single loopback process serves the desk, versioned routes and health checks. Existing CLI and browser tests pass. The catalog remains read-only. |
| 6A.3 · Run intake safely | Move role checks, request supersession and result validation into one service shared by both intake paths. Call `assess` once per turn. Keep urgent handling ahead of search, queue admission and Qwen. | Simulate a slow search, then send an urgent turn. The urgent script returns immediately. The earlier result cannot replace it. A role change or expired session suppresses pending evidence. |
| 6A.4 · Manage retrieval resources | Give the process one owner of local Qdrant. Open the verified index and E5 session lazily in a bounded worker. Close cleanly on shutdown. Check the active corpus revision and extraction decisions before and after each search. Evict the session on revision changes. | A busy, stale or missing index yields a controlled referral. A withdrawal during lookup suppresses the hit. Two simultaneous cases never exchange texts, answers or evidence. Run with one worker until storage supports sharing. |
| 6A.5 · Connect review actions | Keep training tickets separate from research evidence. Recheck ticket ownership, case version and source revision before edit, approval or copy. Handle duplicate submissions once. Expire approval on changes. | Copy is available only after an executive approves the current synthetic ticket. A fabricated reference, a replay after an edit and a real PDF citation all fail. |
| 6A.6 · Integrate optional wording and feedback | Start with templates. If explicitly enabled, inject the restricted Qwen adapter only for eligible synthetic tickets after evidence checks. Keep model work bounded and outside the intake worker. Capture structured ratings tied to the displayed version. | Timeout, invalid choice or unavailable Ollama preserves the verified template. No prompt is sent on a stop or PDF review. A new rating for the same version replaces the old one. No free text enters feedback. |
| 6A.7 · Observe and test | Emit request ID, route, reason, artifact versions, stage duration and failures. Exclude complaint text, facts, prompt and model content, tokens used for authentication, and customer identifiers. Exercise a local browser and concurrent API clients. | Publish a reproducible QA record with test environment, successes, timeouts, p50, p95, mean and peak memory. Keep failed checks visible. Record a rollback procedure and update `GPT.md`. |

**First change to make** · Start with 6A.1 in a branch based on `phase-5c-grounding`. Capture the current JSON for a made-up UPI clarification, an urgent ATM report, blocked secret input, a referral and a verified research result. Replace variable IDs with fixture values. Run the same contract tests against the existing and proposed routes before moving the UI.

## Proposed endpoints

| Method and path | Responsibility | Access |
| --- | --- | --- |
| `GET /health/live` and `GET /health/ready` | Process liveness and coarse capability status. A missing optional model cannot disable urgent help. | Local. No paths or exception details. |
| `GET /v1/sources` and `GET /v1/sources/{source_id}` | Reuse the existing catalog shape. | Preserve the local read-only catalog. Protect the combined deployment before exposing it. |
| `POST /v1/intake` | Re-evaluate the fictional text, question language and confirmed fields for one turn. | Executive |
| `POST /v1/training/drafts` | Prepare a constrained handbook draft from a supported training scenario. | Executive |
| `POST /v1/training/drafts/{ref}/actions` | Review, edit, flag, approve, reject or copy the current ticket. | Owning executive |
| `POST /v1/training/feedback` | Record an optional helpfulness choice and controlled reason for a displayed version. | Owning executive |
| `POST /v1/training/handbook` and `POST /v1/training/flags/{ref}/resolve` | Maintain fictional handbook records and resolve flags. | Reviewer |

Use the existing temporary role links on loopback during 6A. Production authentication, persistent access rules and retention belong to 6B. Use server-created opaque references for training tickets. Keep complaint turns transient. Persist neither raw complaints nor generated material in the local training adapter. Clear temporary state on restart.

## How the UI should read an intake response

Use `route` as the discriminator. A normal business decision can return HTTP 200 even when the next step is a referral.

| Route | Required display | Forbidden output |
| --- | --- | --- |
| `urgent` | Reviewed local script, safety source, team and any follow-up topics | Search results, model wording, questions and approval |
| `blocked` | Fixed explanation and a clear-input action | Original text, sensitive fields and a model request |
| `clarify` | One localized question and allowed choices or a date field | Guessed answers and citations |
| `refer` | Reason and specialist team | Unverified claims and substitute evidence |
| `evidence_review` | Internal note, full extracted evidence, shared conditions, exact citation and extraction status | Customer draft, approval ticket and copy-to-customer action |

Return 401 for an expired session, 403 for the wrong role, 409 for a replaced turn or stale ticket and 422 for invalid input. Keep error bodies short, typed and free of submitted values. Return 503 only when the service cannot produce a safe outcome. Keep urgent help available in the existing UI even during service failure.

## Acceptance and handoff

- [ ] All [Phase 5C checks](phase-5c.md) and the original lab and desk suites still pass. The optional search method remains independently selectable.
- [ ] Every endpoint has a contract test covering success, invalid input, denied access and relevant timeouts or stale versions. Include keyboard and small-screen checks for the existing desk.
- [ ] Record cold and warm timings separately. Measure the [BRD](BRD.md) target of mean below 5 seconds and p95 below 8 seconds at ten concurrent users from submit to reviewable output. Report degraded results and errors separately. Keep the 8 GB laptop run separate from cloud measurements.
- [ ] Verify that an emergency turn cannot queue behind inference. Confirm that a source withdrawal invalidates review and copy. Inspect test logs and exported diagnostics for sensitive values. Add a network-isolated CI check for the model runtime and record denied outbound attempts. Confirm that the optional local model adapter only uses the configured loopback service.
- [ ] Document the API contract, how to run it and how to revert to the existing local desk. Keep the trained model optional and validate template-only operation.

The 6A milestone ends at a tested local integration. [Independent evaluation](acceptance-tests.md), source approval, production authentication and storage, containers and cloud deployment have separate release decisions. No step in this roadmap grants a pilot or authority to send banking advice.
