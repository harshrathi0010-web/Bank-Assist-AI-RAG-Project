# Phase 2B · Find the right row

**Research exercise, 21 December 2026.** The original finder returns pages. The new commands prepare smaller passages and rank them by matching terms. Two UPI rows on the same page make a useful first exercise. Everything runs locally. Use synthetic text only, including in the terminal, where command history may be saved.

[Python walkthrough](learning/08-python-in-action.md) · [Progress](../GPT.md) · [Phase 2 plan](phase-2-plan.md)

## Try it in Windows Command Prompt

Use a current checkout containing [research.py](../bankassist/research.py). The older study revision `54e35f0` contains the first four commands only. Keep separate local edits intact. The [setup guide](development.md) covers Python 3.11–3.14. On macOS and Linux use `python3` for setup, then `.venv/bin/python`.

Run one line at a time from the project root. Skip setup if the environment is ready. Only setup and collection may need the network.

```bat
py scripts\setup.py
.venv\Scripts\python.exe -m bankassist collect --source S1
.venv\Scripts\python.exe -m bankassist prepare
.venv\Scripts\python.exe -m bankassist review
start "" "data\local\review.html"
```

With S1 alone, expect six passages. The review page shows the original PDF, the raw extraction and the passages side by side. Each column scrolls separately. Expand the shared conditions below. Poppler's `pdftoppm` supplies an optional preview image. Without it the local viewer tries an embedded PDF. The PDF link also opens the original file directly.

```bat
.venv\Scripts\python.exe -m bankassist find "cash not dispensed"
.venv\Scripts\python.exe -m bankassist search "I sent money to my sister by UPI" --limit 1
.venv\Scripts\python.exe -m bankassist search "UPI shop confirmation missing" --limit 1
.venv\Scripts\python.exe -m bankassist search "UPI se paise kat gaye"
```

| Input | Look for | Why |
| --- | --- | --- |
| Exact ATM phrase | `S1 p.4` in the old finder | It locates text anywhere on the page. |
| Transfer to a person | `S1`, page `4`, locator `4(a)` | The search vocabulary pairs “sent” with “transfer”. |
| Shop without confirmation | `S1`, page `4`, locator `4(b)` | “Shop” adds “merchant” to the search terms. |
| Unspecified UPI debit | `insufficient_evidence` and no hits | A channel alone is too broad. The research tool cannot establish the facts of a complaint. |

## Original table versus extracted text

The page was inspected against the [registered S1 revision](../data/sources.json). Use the local review page for the actual text. The table below describes the boundaries so the downloaded document stays outside Git.

| Original S1 layout | What plain extraction does | How the passage builder handles it |
| --- | --- | --- |
| Page 3, general instructions | Puts shared conditions on an earlier page | Associates this context with each in-scope table row. Keeps it out of keyword scoring to avoid repeated terms. |
| Page 4, 1(a) | Wraps the ATM incident across lines | Keeps the complete row and heading. |
| 2(a) | Interleaves a short card-transfer heading with text | Preserves the heading and its own conditions. |
| 2(b) | Emits the shared columns once after the point-of-sale incident | Retains both cells with that incident. |
| 2(c) | Emits the online card incident alone | Attaches the same two cells to this incident without copying the previous incident. |
| 3(a) | Produces another transfer row | Uses it as a boundary. IMPS is outside the S1 topics in the catalog. |
| 4(a) | Places the beneficiary incident immediately before the merchant incident | Ends the passage before the merchant row. |
| 4(b) | Ends the page with the merchant incident | Keeps its separate conditions. |

## How the new Python code works

1. [The CLI](../bankassist/__main__.py) calls [research.register()](../bankassist/research.py) to add four commands. `research.run()` chooses the operation. The original `find` and the read-only API still work independently.
2. [passages.prepare()](../bankassist/passages.py) validates the original PDF with Phase 1 code, extracts it again and compares the result with the native JSONL file. The preparation step reads that snapshot without modifying it. It never reads OCR output. If a required page is a scan, the corresponding layout cannot be used.
3. [layouts.py](../bankassist/layouts.py) associates a particular PDF fingerprint with expected pages and a parser. `payment_rows()` checks ordered boundaries before normalising whitespace. `_faq()` retains page breaks until it has both ends of the answer. The `SectionText` dataclass holds the result. Missing or ambiguous boundaries reject that source.
4. `Passage` adds a stable source, revision and locator ID, plus the edition, URL, scope and candidate status. Bank and effective dates stay unknown until verified. `Corpus` records accepted inputs, skips and rejections. Rebuilding atomically replaces `data/local/passages.json`. Repeated builds over the same files produce the same IDs.
5. [review.py](../bankassist/review.py) fills an escaped [HTML template](../bankassist/review.html) using only the prepared S1 revision. Open `data/local/review.html` locally. Regenerate this snapshot after each rebuild.
6. [search.BM25](../bankassist/search.py) counts how often words appear in each passage and how many passages contain each word. Common words contribute less. Repetition has diminishing returns, and length normalisation reduces the advantage of long answers. Scores are relative ranking values. They do not measure probability or policy correctness.
7. [benchmark.py](../bankassist/benchmark.py) runs synthetic probes against both passage-level literal matching and the new ranking method. The queries stay outside the searchable text.

`search` accepts `--topic upi`, `atm`, `cards`, `fraud` or `kyc` and `--limit 1` through `5`. The explicit topic wins. Otherwise a single named channel can narrow the results. The three query expansions are recipient to beneficiary, sent to transfer and shop to merchant. Broad matches alone are filtered. Each result includes its URL, locator, review status, score and passage ID. Use the ID to inspect the complete passage in the local file.

## Repeat the development comparison

Collect the other supported sources if absent, then rebuild. The project can also reuse a complete Phase 1 native collection. With cached originals, `collect --offline` can regenerate the native records.

```bat
.venv\Scripts\python.exe -m bankassist collect --source S3
.venv\Scripts\python.exe -m bankassist collect --source S8
.venv\Scripts\python.exe -m bankassist collect --source S9
.venv\Scripts\python.exe -m bankassist prepare
.venv\Scripts\python.exe -m bankassist benchmark
.venv\Scripts\python.exe -m pytest -q
```

| Input | Prepared material | Count |
| --- | --- | ---: |
| S1 | Page 4 rows with page 3 context | 6 |
| S3 | KYC fraud advisory with the signature and contact footer removed | 1 |
| S8 | Questions 24 and 26, including Q24 across pages 6 and 7 | 2 |
| S9 | ATM questions 18 through 22 on page 3 | 5 |

On 21 December 2026, the 14-passage build yielded the following counts. Each probe has one expected passage.

| Development comparison | Observed |
| --- | ---: |
| Full phrase found in the intended passage | 2 of 10 |
| Expected passage ranked first | 9 of 10 |
| Expected passage among the first five | 9 of 10 |

The literal test checks a complete query inside the heading and body. The ranked test includes tokenisation, three vocabulary expansions and channel filtering. The score difference reflects the whole search method. The remaining miss was “ATM se paise nahi nikle”. The only matching term was too broad. These ten examples are visible to developers and include a single Hinglish query. They cannot establish general accuracy, multilingual performance or deployment readiness.

`data/local/benchmark.json` includes query, expected ID, top five IDs, rank and scoring time in microseconds. Timing excludes reading the files and building the in-memory BM25 statistics. Rerun the benchmark after changing the corpus. The [independent scenarios](acceptance-tests.md) remain separate.

## Failure modes and boundaries

- S2 and S5 are reference links. S4, S6, S7, S10 and S11 have no implemented layout in this version. A missing local source is skipped. A detected input mismatch is reported under `rejected` and returns exit code 1. Valid sources can still be inspected. No passages also returns 1.
- If the catalog, a prepared PDF or native text changes, rerun collection and preparation. Review any changed edition first. Local checksums detect accidental changes. They do not authenticate an editor. Keep local review files and reports out of Git.
- The CLI stops before reading the catalog for a short list of urgent and unsupported phrases. Try `search "unrecognised debit"` or `search "partial cash"` to see `urgent_review` or `outside_scope` with no hits. The rules can miss paraphrases and overreact to other words. There is no live fraud service, approved emergency script or customer decision.
- This is a local research baseline. Search has no customer endpoint. No document is marked approved. The [multilingual lab](phase-2b-flow.md) uses separate synthetic passages. Policy review remains pending. Keep unreviewed bank material out of an embedding service.
