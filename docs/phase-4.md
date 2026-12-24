# Phase 4 · Find and evaluate evidence in real documents

**23 December 2026 · Local research with fictional questions.** The training desk can demonstrate a review decision, but it cites a fictional handbook. The PDF tools can locate a literal phrase, but a customer may describe the same incident in different words or another language. Neither tells us whether a multilingual search finds the correct row of a real document.

**Update** · [Phase 4D](phase-4d.md) adds a CPU ranking method, comparison dashboard and separate wording diagnostics. [Phase 4C](phase-4c.md) now measures 250 new fictional scenarios and shows raw search separately from confirmed intake. [Phase 4B](phase-4b.md) now adds an Executive intake tab, typed confirmations, a separate scripted conversation evaluation and a [Python lesson](learning/11-complaint-intake.md). This page describes the original PDF retrieval benchmark.

## The problem in one example

A transfer to a friend and a purchase from a shop may both be described as “UPI se paise kat gaye”. Even a correct page match cannot distinguish them. Our development labels point to two different rows of S1 on page 4. When the payment type is missing, ask for it. When it is known, compare the retrieved row with the expected row. Keep the shared instructions on page 3 visible to the person checking the source.

## Plan and boundaries

| Stage | What we build | How we check it |
| --- | --- | --- |
| 4A · Document retrieval | Verify the PDFs and their page records, preserve table rows and FAQ boundaries, index with multilingual E5 in a separate local Qdrant database, return versioned citations, and record extraction checks. | Reject changed files, preserve context, inspect missing or withdrawn evidence, and check that repeated builds produce the same set of citations. |
| 4B · Complaint handling | Begin with fictional English, Hindi and Hinglish queries, pre-search stops and a clarification for ambiguous UPI payments. Later connect validated facts to institution, incident date and approved procedures. | Run stop cases even without a model or database. Test the difference between missing facts, urgent reports, and unsupported requests. |
| 4C · Evaluation | Compare BM25, vector search and reciprocal rank fusion on the same frozen questions. Record top-ranked mistakes, the first five results and timing by language and topic. | Start with development labels. Obtain independently reviewed policy labels and translations for the [250-case design](acceptance-tests.md) before any pilot decision. |
| [4D · Ranking](phase-4d.md) | Widen the candidate pool and rank eligible passages using evidence cues and weighted fusion. | Compare a frozen baseline, filters, changed scores and an optional cross-encoder on the same queries. Inspect new wording separately. |

An extraction check records a local reader's assessment of the PDF transcription. A bank would still need to confirm the applicable institution, dates, procedures, permitted wording and reviewers. No passage in this experiment authorises a customer reply. The [Phase 3C desk](phase-3c.md) remains a separate simulation.

## Run the first implementation

Use PowerShell in the project folder. Keep your existing virtual environment. If you ran the multilingual lab before, the model and packages are already cached. Use only invented questions, since the shell can save command history.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist collect
& $py -m bankassist policy build
& $py -m bankassist policy search "ATM se paise nahi nikle" --limit 1
& $py -m bankassist policy evaluate
Start-Process .\data\local\policy\evaluation.html
```

- On a new machine, follow [the Python setup](development.md), install `requirements-lab.txt` with the same Python interpreter and run `& $py -m bankassist lab setup` first. The optional wording model is unnecessary.
- Normal collection checks the local cache and downloads missing pinned files. To limit downloads to this experiment, replace the collection line with `'S1','S3','S8','S9' | ForEach-Object { & $py -m bankassist collect --source $_ }`. Use `collect --offline` if the PDFs are already present and you want to prevent network access.
- A complete run of the four supported layouts prints 14 passages and 15 vectors. A partial build lists what it skipped. Evaluation requires all targets and stops on a missing or withdrawn target. Check the exit status before opening a report. An earlier report can remain on disk after a failed run.
- If the model is unavailable, try `& $py -m bankassist policy search "ATM cash not dispensed" --method bm25`. This checks native records and works without Qdrant. A hybrid run never silently changes methods.

## Try a payment complaint

```powershell
& $py -m bankassist policy search "UPI se paise kat gaye"
& $py -m bankassist policy search "UPI se dost ko paise bheje par usko nahi mile"
& $py -m bankassist policy search "Dukaan par UPI se payment ki par merchant ko confirmation nahi mila"
& $py -m bankassist policy search "Card payment at a shop" --channel card-pos
& $py -m bankassist policy review S1 '4(a)'
```

The first query returns a clarification in three languages without opening a PDF or calling a model. With the full development snapshot, the friend and shop searches return S1 4(a) and 4(b) respectively. Use the citation link and the context link together. The final command prints the extraction and shared conditions for comparison with the original. Its output is for a person inspecting the text.

A search can use `--method bm25`, `--method vector`, `--method hybrid` or the current default `--method ranked`. Choose `--topic` for a product filter. The optional `--channel` supports `card-transfer`, `card-pos`, `card-online`, `upi-person` and `upi-merchant`. The CLI also recognises a small set of product and channel words. Check the returned filters. They are search hints, never proof of transaction facts. Conflicting clues can stop a search.

## Check or withdraw a transcription

1. Run `policy review` for the source and locator, then compare the words, table headers, continuation pages and shared conditions to the original PDF.
2. To record a local check after completing it, copy the returned fingerprint. Run `& $py -m bankassist policy review S1 '4(a)' --record checked --fingerprint $fingerprint` with that value assigned to `$fingerprint`. Use `withdrawn` to exclude a defective extraction. Inspect again before recording a new check.
3. Add `--checked-only` to a search to exclude unchecked passages. Default research search includes unchecked candidates. A withdrawal excludes the exact extraction from both ranking methods even though the local database still holds its vector.

Decisions stay in `data/local/policy/reviews.json`. The fingerprint includes the PDF revision, extracted words, metadata and shared context. A changed passage starts unchecked. Use a single local operator. This editable file has no staff identity or audit guarantees. A reviewer checking transcription cannot publish a bank policy through this tool.

## Follow a query through the code

```mermaid
flowchart TD
    A[Fictional question] --> B{Pre-search checks}
    B -->|Stop| C[Urgent review, clarification or no result]
    B -->|Continue| D[Recheck PDF and extraction]
    D --> E{Eligible passages?}
    E -->|None| F[No evidence]
    E -->|Available| G[BM25 keywords]
    E -->|Available| H[E5 and local Qdrant]
    G --> I[Combine ranks]
    H --> I
    I --> J[Show citations and shared context]
```

| File | Responsibility |
| --- | --- |
| [passages.py](../bankassist/passages.py) and [layouts.py](../bankassist/layouts.py) | Reconstruct the pinned native layout. Verify original bytes and compare the regenerated pages to the saved extraction. Preserve shared cells and cross-page FAQs. |
| [evidence.py](../bankassist/policy/evidence.py) | Create the citation, split S3 before the recommendations, fingerprint the extraction and apply eligibility rules. |
| [index.py](../bankassist/policy/index.py) | Store 384-dimensional E5 embeddings in a separate revision-specific Qdrant collection. Verify metadata, point membership, dimension and vector norms. |
| [retrieval.py](../bankassist/policy/retrieval.py) and [CLI](../bankassist/policy/__init__.py) | Screen before retrieval, select eligible IDs, and compare keyword and dense rankings. Return source references only. |
| [probes.py](../bankassist/policy/probes.py) and [evaluate.py](../bankassist/policy/evaluate.py) | Keep expected locations separate from indexing. Score every search and count stopped answerable queries as misses. |
| [report.py](../bankassist/policy/report.py) | Render the fixed development examples with ranked locations in an offline, keyboard-accessible report. |

**Why 15 vectors for 14 passages?** With the heading, topics and E5 prefix, S3 had 574 tokens in the tested tokenizer. The two parts used 329 and 268 tokens including their repeated heading. The encoder rejects overlong input. Matching either part counts once for the parent advisory. S1 instructions are available through the parent citation and review command so repeated instructions do not dominate search.

**How are ranks combined?** Each appearance at rank r adds 1 / (60 + r). A passage appearing near the top of both lists can beat a passage found by one method alone. The local vector search is exact on this tiny collection. No approximate search speed claim is made. Repeating a build verifies and reuses an unchanged collection. A changed snapshot gets a new collection. Old collections remain on disk.

## Results on 23 December 2026

Four cached RBI documents passed the existing verification checks. S1 contributed six payment rows, S3 one advisory, S8 two KYC FAQs and S9 five ATM FAQs. Five other PDF layouts remain unsupported. S2 and S5 remain reference links. All are candidates. A locally verified revision may have been superseded.

The development set has 14 scenarios, each written in English, Hindi and Hinglish. The primary comparison gives all methods the same 14 passages without topic or channel filters. Each scenario has one expected parent. The report records full revision-specific IDs in `data/local/policy/evaluation.json`.

| Method | First choice right | Expected passage in top five | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 21/42 | 26/42 | 61.9% | 0.5595 |
| E5 vector | 35/42 | 42/42 | 100% | 0.9028 |
| Hybrid | 37/42 | 42/42 | 100% | 0.9306 |

Recall@5 counts searches with the target in the first five. MRR@5 averages 1 divided by its rank, with zero for absence. Ranking second earns 0.5. The 95th percentile uses nearest rank on warm retrieval calls. Startup, file verification, loading and answer generation are excluded. These timings cannot establish the end-to-end target in the [BRD](BRD.md).

| Hybrid miss | Expected | First choice | Target rank |
| --- | --- | --- | --- |
| D03 · Physical card at shop, English | S1 2(b) | S1 2(c) | 2 |
| D03 · Hindi | S1 2(b) | S1 2(c) | 4 |
| D03 · Hinglish | S1 2(b) | S1 2(c) | 2 |
| D05 · Transfer to a friend, Hinglish | S1 4(a) | S1 4(b) | 2 |
| D12 · ATM recredit timing, Hindi | S9 Q20 | S9 Q21 | 3 |

The separate filtered search diagnostic ranked the target first 41/42 times. Filters were developed after inspecting these questions and left one eligible passage in 14 searches. D12 in Hindi still ranked the compensation question above the timing question. All 15 scripted pre-search checks stopped as expected. This includes an urgent **route label** only. The CLI has no customer messaging capability.

## Next engineering and review work

- Keep the 45 public contrast pairs from [Phase 4C](phase-4c.md) out of independent scoring. Obtain fresh private examples and review the remaining retrieval misses.
- Independently review the Phase 4B questions and safety handling. Add institution-specific applicability and test fallback paths with unseen cases. The current examples cover a limited vocabulary. A plausible nearest match can be irrelevant. Never enter real customer data.
- Add independent review of source coverage, labels and translations. Compare with manual search. Measure citation support and grounded claims only after reviewed drafts exist. Complete [the release checks](acceptance-tests.md) before considering a pilot.
