# Phase 6E.1 · Review and version real PDF evidence

**31 December 2026 · Local staff training**

The customer chat uses five fictional guides. The research tools can already extract passages from pinned PDFs. A correctly transcribed passage alone cannot establish which bank, incident date or use it applies to. Phase 6E.1 gives staff a way to record and check that decision inside the accounts portal.

## Blueprint

1. Rebuild candidate passages from the registered PDF bytes and native pages. Show the heading, edition, pages, exact text, shared conditions, scope note and identifiers. List missing and unsupported sources separately.
2. An active executive compares a passage with its local PDF and proposes one fictional bank, an inclusive incident window and a deadline for rechecking the review. The bank and dates are exercise inputs. Never derive them from a publication date.
3. A different administrator account independently checks the evidence. The admin may approve for internal training, reject, or retire an approval. Both people attest to checking the passage and its shared conditions. Each decision records the reviewer, time, version and exact revision.
4. Check the approved version against a fictional case. Recheck the evidence, extraction withdrawals, active decision, review deadline, scope and incident date on each lookup. Any mismatch excludes it.
5. Preserve the event history across restarts. Test role separation, missing files, stale tabs, simultaneous decisions and safe failures on SQLite and PostgreSQL. Keep the customer chat, complaint workflow and model prompts independent.

### Release boundary

This phase authorises an internal training exercise only. It cannot establish real bank applicability or permit replies to customers. The admin's **Documents** page still manages the fictional handbook. **Source review** is a separate staff workspace. Integrating this decision into a staff preview for customer chat is the next milestone.

## Try it in PowerShell

Use the project folder. Save open editors and keep any local edits safe before changing branches. Stop the previous server with Ctrl+C.

```powershell
git status --short
git fetch origin
git switch phase-6e1-source-review
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist accounts --open
```

Leave that terminal open. Use the [existing accounts setup](phase-6b-accounts.md) if this is a new installation. Your earlier admin and staff accounts continue to work in the same database. This feature adds a table on startup. It needs no new packages, E5 index, Qwen model or database reset.

**If no passages appear**, check **Unavailable sources** at the bottom. Use `& $py -m bankassist collect --offline` to rebuild native pages from the existing PDF cache. Use `& $py -m bankassist collect` for missing registered PDFs when online. Refresh after collection. Never accept changed bytes just to make a source appear. Reference links, unsupported layouts, missing PDFs and rejected checks remain outside the queue. A collection with all currently supported layouts produced 14 passages from S1, S3, S8 and S9 in our local test. Your available set depends on your files.

## Walk one passage through review

Use only fictional identities, dates and bank scopes. This exercise does not establish the actual effective dates of any publication.

1. **Admin** — Open **Executives**. If you need an executive, choose **Invite executive**, create a one-time code, and use **Join with staff invitation** in a fresh tab. Keep the code private. An existing active executive can sign in directly.
2. **Executive** — Choose **Source review** and search for `S1:1(a)`. Choose **Download verified PDF**. Compare the selected passage with page 4 and the shared conditions on page 3 of that specific edition. Expand **Scope and file details** for the document and passage identifiers.
3. **Executive** — For this fictional exercise choose **Training bank A**, incidents from **2026-01-01** through **2026-12-21**, and a review deadline in the future. Check the attestation only after comparing the evidence. Submit version 1. If facts are missing, leave it unsubmitted.
4. **Admin** — Open **Source review**, refresh, filter to **Pending** and inspect the same source and the dates independently. If the proposed scope needs revision, reject it with a reason. The executive can submit a fresh version. If the scope and evidence match the exercise, attest and choose **Approve for training**.
5. **Either staff role** — Use **Check a fictional case**. Test **Training bank A** on **2026-12-21**, then change the bank to B. Try A on **2026-12-22**. Only the first case should pass. An expired review overrides any incident window.
6. **Admin** — Choose **Retire approval**, select a reason and confirm. A stale open tab can no longer pass that eligibility check. Refresh the executive tab. The retired event remains in **Review history** and the next submission starts a new version.

There is one open review per passage. Retire a previous approval before proposing a replacement or a different bank. Reject an outdated pending proposal before resubmission. Only one fictional bank can be in scope for a given passage at a time.

## What a version protects

| Identifier | Meaning |
| --- | --- |
| `S1:1(a)` | Logical source and locator. The history stays under this key across editions. |
| PDF SHA-256 | Exact pinned file in the source register. |
| Passage fingerprint | Full extraction including source metadata, text, pages, heading and shared conditions. |
| Version | A fresh proposal for a specific passage fingerprint and scope, even if the bytes are unchanged. |
| Sequence | Increases with each decision. A stale tab receives a conflict rather than replacing a newer decision. |

For example, proposal 1, rejection, proposal 2 and approval create four events. Version 2 is active at sequence 4. A client holding sequence 1 must refresh. The incident range and **Review valid through** are inclusive. Review expiry uses the server's current UTC date. The fictional incident date is independent of that clock.

A missing or changed file, withdrawn extraction or invalid reviews file suspends eligibility while that condition persists. Returning to the exact original evidence can clear a temporary block. To permanently end an approval use **Retire approval**. An expired or blocked decision remains visible in history. Even with a missing PDF, administrators can reject a pending proposal or retire an approval.

## Read the implementation

- [source_registry.py](../bankassist/platform/source_registry.py) reuses [PDF verification](../bankassist/passages.py) and the [extraction fingerprint](../bankassist/policy/evidence.py). It reads the local research withdrawals each time. The research CLI's `checked` flag never grants training approval. The two staff attestations here are separate and do not edit the research file.
- [source_routes.py](../bankassist/platform/source_routes.py) checks the current account and staff role before expensive work and verifies access again before returning data or writing a decision. Server-side code owns reviewer identity, source, timestamps and versions. The request cannot supply PDF bytes, a filesystem path, extracted text or an approval status.
- [sources.js](../bankassist/platform/static/sources.js) shows the same queue to both staff roles with distinct actions. The browser fetches verified PDFs through the staff session. No PDF text goes to the customer chat, feedback, tickets or model. The local file is used for comparison even if a publisher replaces the file at its URL.
- The application appends to `source_review_events` in the existing accounts database. SQLite and PostgreSQL use the existing serialized write transactions. The application never updates old decisions. This is local audit history and relies on trusted database and file access. The history preserves fingerprints and edition metadata. Original text and files stay in the local research store.
- The library reparses the supported local documents on each review operation outside the database write transaction. Eligibility reflects that check. A later use must recheck it. Keep the PDF cache stable while reviewing. If a source changes, confirm the new review status before using it.

| Staff API | Purpose |
| --- | --- |
| `GET /v1/source-reviews` | Verified passages, effective statuses, decision histories and collection problems |
| `GET /v1/source-reviews/pdf/{checksum}` | Download a registered, hash-verified local snapshot |
| `POST /v1/source-reviews` | Executive submits, admin approves, rejects or retires |
| `POST /v1/source-reviews/check` | Test a selected revision and sequence against a fictional bank and incident date. Always returns `customer_ready=false`. |

## Repeat the tests

```powershell
& $py -m pytest -q tests/test_source_review.py tests/test_accounts.py
& $py -m bankassist quality --strict
```

The API tests use temporary accounts, fictional extractions and an isolated database. The account workflow also runs on an isolated PostgreSQL schema in CI. The browser exercise uses a disposable accounts database with locally collected PDFs. It simulates the two review actions to verify the workflow. It does not certify any passage. A source owner and an independent policy reviewer must assess real applicability before any future release.
