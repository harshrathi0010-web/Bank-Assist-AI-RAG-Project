# Phase 2 · From a banking PDF to a traceable search result

**Goal** — Given a synthetic complaint, find the relevant passage and show the original document, version, page and section. When a key fact is missing, say what the executive must clarify. Keep generated customer replies for a later phase.

The [starting version](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/tree/54e35f033f0c33028e14ee4f0cb195f6f49f5822) already has environment setup, document collection, a literal phrase finder and a read-only catalog API. The work below separates learning that implementation from designing the retrieval layer. The session lengths are suggestions.

## What we will demonstrate

Use two synthetic cases throughout the phase.

> “I sent money to my sister. It was debited but she hasn't received it.”

> “I paid a shop with UPI. My balance went down but the shop never got confirmation.”

Both can lead to page 4 of S1. Finding that page alone cannot distinguish the cases. A reviewer should be able to inspect the separate transfer and merchant rows, including their conditions. If the only message is “UPI se paise kat gaye”, ask about authorisation and payment type before selecting a rule. An unrecognised debit must take the urgent path before routine retrieval.

## 2A · Understand and reproduce the existing work

| Session | Time | Work together | Evidence of understanding |
| --- | --- | --- | --- |
| 1. Establish the baseline | 20 min | Check the Git root, branch, upstream, local edits and incoming commits. Preserve separate work before integrating. | Explain which files are local and which are tracked on GitHub. |
| 2. Set up Python | 35 min | Read the [setup script](learning/01-setup.md). Trace the command with and without the optional download switch. | Explain how Python chooses the interpreter and why a failed test stops setup. |
| 3. Follow a command | 40 min | Trace [command routing](learning/02-commands.md) and [catalog validation](learning/03-catalog.md) for S1 and S2. | Predict which entry can be downloaded and what an invalid entry would do. |
| 4. Collect a PDF | 50 min | Follow [download, verification, extraction and OCR](learning/04-collection.md) for S1. Inspect one JSON line and the run report. | Find the fields that identify a page. Explain why an image-only page needs review. |
| 5. Find and inspect evidence | 35 min | Read [phrase search and the API](learning/05-preview-api.md). Compare the original PDF with a local excerpt. | Locate “cash not dispensed” on S1 page 4 and explain why a paraphrase may miss. |
| 6. Test failure cases | 40 min | Work through the [tests](learning/06-tests.md) and [project settings](learning/07-tooling.md). | Explain the difference between the 20 automated code tests and the proposed customer-support scenarios. |

**Teaching format** — Begin with one business question. Predict what the next block of Python will do, read the lines in execution order, run a small example and check the actual result. End each session by explaining one failure case in plain English.

### Session 1 · Read-only checks

Run these in the VS Code terminal in the clone. They inspect Git state without merging changes or displaying the contents of private configuration files.

```sh
git rev-parse --show-toplevel
git status --short --branch
git log -1 --oneline
git log --oneline HEAD..origin/main
git diff --stat
git diff --cached --stat
```

The comparison uses the last known state of origin/main. Untracked files appear in status but do not appear in the ordinary diff summary. If another tool generated a second application, keep that work intact. Back up the full local project outside the repository, including untracked files, before any integration. Review each overlapping path, especially the dependency list, ignore rules and package entry points. Never paste credentials or real tickets into a review.

### If Git says an untracked file would be overwritten

A local file and an incoming tracked file can share a name such as `.gitignore`. Git can fetch the commits and stop before merging, leaving the current folder intact. Deleting a single file may expose another conflict. Do not discard the local implementation.

If the baseline commit is available, use [a Git worktree](https://git-scm.com/docs/git-worktree) to read and run it in a separate folder. In Windows Command Prompt, run the following once from the original repository root.

```bat
git worktree add -b phase-2-study "..\BankAssist-Study" 54e35f0
code -n "..\BankAssist-Study"
```

- `git worktree add` creates another checkout that shares this repository's Git history.
- `-b phase-2-study` creates a separate local branch. The original branch and its pending edits stay in the original folder.
- `..\BankAssist-Study` places the new folder alongside the original clone. This is a working copy, not an independent backup.
- `54e35f0` selects the exact code used for these lessons. The teaching notes were written later and can be read on GitHub.
- `code -n` opens a new VS Code window. If the command is unavailable, use **File → Open Folder** and choose the study directory.

If the study branch or folder already exists, use `git worktree list` to locate it instead of forcing creation. If Git cannot resolve the commit, fetch the history with `git fetch origin main` and verify the repository before retrying.

In the **new** VS Code terminal, `git status -sb` should show `## phase-2-study` and no pending paths. Check for `scripts/setup.py` and `bankassist/`. In the original terminal you will still see the original files. The two folders do not automatically merge. Review and reconcile local work separately.

### What the starting snapshot proves

| Evidence | Interpretation |
| --- | --- |
| 11 catalog entries | Nine pinned PDFs and two reference links. A link alone has no verified local pages. |
| 41 pages in the initial collection | 39 had embedded text. Two scans yielded OCR output requiring human review. Recheck the local run for availability. |
| 20 automated tests | The setup, register, collection safeguards, command handling and API have software checks. No customer answer quality score is available. |
| Three read-only API routes | Health, source list and source detail. No live account lookup, automated refund or customer messaging. |

**Exit from 2A** — Reproduce one source from register to original PDF to page record to local search hit. Identify one limitation by comparing a query with its paraphrase. Resolve or isolate any conflicting local work before writing new application code.

## 2B · Build and measure retrieval

**Status on 21 December 2026.** The [Python walkthrough](learning/08-python-in-action.md) reproduces the baseline. Sessions 7–9 have a [working first implementation](retrieval.md) covering four source layouts and ten development examples. Sessions 10–12 now have a [synthetic multilingual experiment and flow diagrams](phase-2b-flow.md) with a separate challenge set. Source approval, wider coverage and independent evaluation remain open. The table describes the intended scope and checks for each session.

| Session | Build | How we will check it |
| --- | --- | --- |
| 7. Clean and review | Keep raw text unchanged. Create a separate cleaned version, remove repeated headers and preserve numbers, negations, exceptions and table columns. Record image and extraction problems. | Compare representative pages with the PDF. Quarantine unclear rows and unreviewed scans. |
| 8. Split by meaning | Create a passage for each complete FAQ answer or table row, retaining section headers and shared conditions. Assign a stable passage ID and keep the issuer, bank, edition, page, row, date scope and review state. | Confirm S1 rows 4(a) and 4(b) are separate. Reprocessing an unchanged snapshot produces the same IDs without duplicates. |
| 9. Build keyword retrieval | Use BM25 to rank passages by their matching words. Keep the current exact finder as a baseline. | Compare exact phrases, partial matches, acronyms and harmless spelling variants. Record the top five passage IDs and elapsed time. |
| 10. Add semantic retrieval | Convert reviewed passages and questions to vectors using the same multilingual model. Store them in a local Qdrant collection with metadata filters. | Test paired English, Hindi and Hinglish examples. A version or permission mismatch must exclude the passage. |
| 11. Combine and rerank | Merge keyword and semantic rankings with reciprocal rank fusion. Try a cross-encoder to reorder the best candidates. | Compare keyword, vector, hybrid and reranked results on the same questions. Keep reranking only if the quality gain justifies the latency. |
| 12. Evaluate and demonstrate | Return ranked evidence, source links, missing facts and a reason when evidence is unavailable. Run a review with synthetic cases from all five topics. | Publish the scorecard, failure examples and a decision on readiness for grounded drafting. |

### Examples that must change the outcome

| Synthetic case | Expected review outcome |
| --- | --- |
| UPI transfer to a person versus a shop payment | Retrieve the correct row for the facts supplied. A same-page wrong row fails. |
| ATM paid only part of the amount | Avoid applying the no-cash rule. Refer when a partial-cash procedure is missing. |
| Two entries for one card purchase | Check authorisation and distinguish a pending entry from a posted duplicate before selecting a procedure. |
| Unrecognised debit after a KYC call | Display the reviewed urgent script immediately, even with search unavailable. |
| Individual KYC address update | Separate general update guidance from bank-specific channels. Exclude material for a different institution. |

### Evaluation and sign-off

1. Use independent synthetic development cases. Keep the [reserved evaluation cases](acceptance-tests.md) outside the index and out of tuning prompts. Label the expected passage IDs before running the experiment.
2. For each run, save the corpus version, search method, query language, expected IDs, top five IDs, latency, exclusion reasons and errors. Compare the same inputs across methods.
3. Compute Recall@5 as the share of answerable cases with all required evidence in the first five results. Report missing evidence, wrong rows, missed urgent cases and avoidable referrals separately. For example, 18 successful cases out of 20 gives 90%. That is an illustration, not a measured score.
4. The [BRD](BRD.md) proposes at least 95% retrieval recall and no missed urgent cases in the safety suite. A wrong critical instruction or disclosure blocks release. Test-only approval labels may be used in isolated synthetic fixtures. Real documents stay candidates until reviewed.
5. Record which limitations remain. A working search demo still requires a separate decision on customer drafting, human approval, access controls and deployment.

**First deliverable** — [Generate the local comparison](retrieval.md) to inspect S1 page 4, its extracted text and the six in-scope passages. Confirm the structure and review status before choosing evidence for the embedding experiment.
