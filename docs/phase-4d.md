# Phase 4D · Put the right passage first

**24 December 2026 · Local PDF research · Human review required**

[Work through one search](learning/13-ranking.md) · [Ranking code](../bankassist/policy/ranking.py) · [Comparison](../bankassist/policy/ranking_eval.py) · [Tests](../tests/test_ranking.py)

In [Phase 4C](phase-4c.md), the executive could ask about the timing of an ATM reversal and see instructions for raising a complaint. The original hybrid search put the expected passage first for 235 of 360 questions. It missed the intended passage entirely in the first five for ten questions. A generator relying on those results would have a weak basis for a reply.

This phase changes which evidence an executive sees first. It keeps the existing PDF index, adds bounded multilingual ranking and measures the effect of filtering separately. The goal is to reduce time spent opening unrelated passages without bypassing the intake checks.

[Phase 4E](phase-4e.md) adds optional ranking explanations, runs a separate vocabulary trial and treats the 48 additional versions below as development data. [Lesson 14](learning/14-ranking-trace.md) traces the Python execution order.

## Decision for the 8 GB laptop

Use the cached multilingual E5 model and BM25 with a small vocabulary as the default. The CPU already runs E5. A second neural model scored fewer first hits on both sets and increased latency in this comparison. Keep the cross-encoder for offline experiments. Ollama, Qwen, a GPU, a new vector database and a new model download are unnecessary for the default path if the Phase 4C environment is intact.

## Run it in PowerShell

From the existing BankAssist-Study worktree, stop the desk with Ctrl+C if it holds the local index. Preserve local edits before pulling. If Git cannot fast-forward, check the changes and stop before running an older version. No fresh clone is needed.

```powershell
git status --short
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw "Check local edits and the current branch" }
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_ranking.py
if ($LASTEXITCODE -ne 0) { throw "Ranking tests failed" }
& $py -m bankassist policy search "ATM gave nothing. When must the debit be reversed?" --limit 1
& $py -m bankassist policy evaluate-ranking
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\ranking.html }
```

The single search should show `research_only`, the clue `timing`, source `S9` and locator `Q20` on the tested snapshot. The dashboard opens as a local file. A server on port 8010 is unnecessary. Check its timestamp before interpreting the numbers. If the command fails before scoring, an older file may still exist.

- **Memory pressure**. If you have Qwen running and need the RAM, use `ollama stop qwen2.5:3b` before the benchmark. Run one evaluation at a time.
- **Missing or stale index**. With the same verified local PDFs and cached E5, run `& $py -m bankassist policy build` and repeat. If documents or packages are absent, use the [setup and collection steps](phase-4c.md#run-on-windows). A changed or withdrawn source needs review. Do not undo a withdrawal just to reproduce a result.
- **Optional comparison**. With the pinned lab cross-encoder already available, run `& $py -m bankassist policy evaluate-ranking --cross`. Open `.\data\local\policy\ranking-cross.html` after success. This runs a second pass and writes a separate report. If the model is missing, omit the flag. There is no silent fallback.
- **Reproduce the earlier experiment**. Run `& $py -m bankassist policy challenge` to see the original unfiltered hybrid control. A single `policy search` already applies product and channel filters where it can, even with `--method hybrid`. These are different comparisons.

## What happens during search

1. [Screen the question](../bankassist/policy/retrieval.py). Urgent, sensitive, unsupported or ambiguous inputs can stop before retrieval. Reject incompatible product or channel cues. Only use fictional queries in this tool.
2. Verify PDF extraction, index revision and eligibility. Exclude withdrawals. Respect `--checked-only` and explicit filters. The unfiltered controls also exclude withdrawals.
3. [Read the question](../bankassist/policy/vocabulary.py). For example, `kab`, `कब` and `deadline` can identify timing. Expand only the BM25 query with controlled vocabulary. The E5 query stays unchanged. A clue never confirms authorisation, a debit or any other transaction fact.
4. Take up to ten distinct parents from each search. Combine their rank weights, retain ten candidates and add a small fixed bonus for a matching document concept. Return at most five full parent citations. Resolve equal scores by dense rank and then stable ID. Repeated chunks cannot take two places. [Lesson 13](learning/13-ranking.md) shows the calculation.
5. The [guided desk](../bankassist/policy/lookup.py) uses confirmed facts and fixed search phrases. It still checks publisher, source, locator and current evidence decisions. A missing compatible passage cannot be replaced with a different row. The separate fictional handbook has its own rules.
6. The optional model scores the same bounded candidate pool after the retrieval session closes. It sees the topic, heading and first 48 body words in batches of two. A single remaining candidate needs no comparison. The full parent stays available for review. This tests one bounded cross-encoder configuration.

The review field describes potential ambiguity. `no_clear_concept` means no recognised clue, `unmatched_concept` means the leading passage lacks that clue, `close_ranks` means the score gap is under 0.04, and `single_candidate` means there was no runner-up for a matched clue. `candidate` only indicates a possible match. Scores and gaps are uncalibrated. No value authorises a customer response.

## Results from the local CPU run

Four verified RBI snapshots supplied 14 eligible parent passages and 15 vectors. The main public set has 120 guidance scenarios with English, Hindi and Hinglish versions. The same scenarios informed vocabulary tuning. Each question has one provisional target. A stop counts as a miss for retrieval. The separate guided benchmark covers 250 scenarios in all.

| Method | First out of 360 | In five | MRR@5 | Warm p95, ms | First on new wording, out of 48 | In five on new wording |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original unfiltered hybrid | 235 | 350 | 0.7871 | 8.0 | 29 | 46 |
| Original hybrid with inferred filters | 265 | 360 | 0.8430 | 8.3 | 31 | 47 |
| New scores without product filters | 360 | 360 | 1.0000 | 10.2 | 37 | 46 |
| **Phase 4D with filters** | **360** | **360** | **1.0000** | **8.9** | **39** | **47** |
| Optional cross-encoder | 261 | 359 | 0.8416 | 232.5 | 32 | 47 |

Filtering alone recovered all ten original top-five misses on the familiar set. The selected method improved first place on 95 additional questions compared with that filtered control. There was only one eligible passage for 124 questions. Among the other 236, the selected ranker placed the target first for 236. Before the document concept bonus, weighted fusion with expanded keywords got 284 first hits across all 360. Both members of a contrasting pair were first on 135/135 pair trials, up from 65/135 on the raw control.

The [additional wording](../evaluation/phase4d/phrasing.psv) was written after selecting the vocabulary and kept separate from the main checks. These 16 synthetic scenarios have 48 related phrasings. Eleven gained first place and one lost it relative to the original hybrid. Eight still ranked the target second to fifth. One asked for clarification. This diagnostic has no independent reviewers. Reusing these misses for future changes turns it into another development set.

These measurements used Linux, Python 3.12.16, a warm CPU model and a tiny corpus. The default run peaked at 622.3 MiB for the benchmark process. The optional run peaked at 636.1 MiB. Neither measures overall laptop RAM. Latency excludes setup, document verification and model loading. The original control uses its existing internal timing while the newer searches include constructing a small lexical index. Cross timing adds its second pass to the ranked search. Do not infer a Windows or production service guarantee. Record a local run on the target hardware.

## Read the dashboard and decide what to do next

- Choose **Regression set**, **Recovered in top five**, English and ATM. Type `A01` and expand the row. Follow the highlighted expected passage across methods.
- Choose **New wording**. The initial list shows all nine misses at rank one. Inspect `X01` for unfamiliar timing language, `X04` in Hindi for a lost first hit, and `X11` in Hinglish for a clarification. Use **Reset** to see all 48. The summary cards cover the whole selected dataset. Filters affect the case list.
- Read the adjacent JSON for per-query ranks, timings, review flags, snapshot, model revisions, settings and software environment. Public HTML includes fictional search prompts. Private HTML omits reviewer wording. Local reports remain outside Git.

The command returns a failing status after scoring if guided decisions or extra controls regress, first hits drop below 85%, recall in five falls below 98%, MRR@5 drops below 0.90, any language or topic falls below 95% recall, or aggregate first or top-five hits fall below either hybrid control. These are engineering checks on the main suite. The optional model and additional wording are diagnostic. A failed check still writes a report. Invalid input, incomplete runs and changed review decisions abort scoring. The main run matched 750/750 guided decisions, including 150/150 urgent cases, plus 12/12 extra controls.

For a future independent run, follow the [two-reviewer workflow](phase-4c.md#independent-review-workflow). Freeze the private fictional sheets and fingerprint before scoring. Pass `--ballots A.psv B.psv --expect <fingerprint>` to `policy evaluate-ranking` using the actual paths and digest. This excludes public and diagnostic wording, disables the extra set and uses the `paired-ranking` output prefix. Agreement between files cannot prove reviewer independence. Real policy drafting, live cases, pilot approval and deployment remain out of scope. Next, measure unseen wording and adjudicate the remaining errors before changing ranking again.
