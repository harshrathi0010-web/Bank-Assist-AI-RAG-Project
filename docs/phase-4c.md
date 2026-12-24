# Phase 4C · Does BankAssist choose the right evidence?

**24 December 2026 · Local regression results · Live pilot on hold**

[Python lesson](learning/12-evaluation.md) · [Frozen questions](../evaluation/phase4c/cases.psv) · [Answer profiles](../evaluation/phase4c/profiles.json) · [Tests](../tests/test_challenge.py) · [Acceptance plan](acceptance-tests.md)

An executive receives “ATM gave nothing. When must the debit be reversed?” Searching for these words alone put S9 Q18 first and missed the intended timing FAQ, Q20, in the first five results. The intake flow asked what information the executive needed. After the executive confirmed timing and the other required facts, the search returned Q20 for inspection. Open **A01 · English** in the report to see both paths.

The earlier 42 guided tests reused development examples. They could not tell us whether a new description would trigger a dangerous response or send the executive to the wrong row. This phase adds a separate multilingual test set, a case-by-case report and a way to evaluate new, privately reviewed fictional cases later.

[Phase 4D](phase-4d.md) now compares this frozen raw baseline with a new default ranker. The original hybrid results remain available here. The guided flow now uses the new candidate order and retains its existing source checks.

## Run on Windows

In the existing BankAssist-Study PowerShell terminal, stop any previous desk process with Ctrl+C. Save a separate copy of unsaved work. Pull only if your working copy can fast-forward. Check `git status --short` if Git stops.

```powershell
git pull --ff-only origin main
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist policy challenge --validate-only
& $py -m bankassist policy challenge --stops-only
```

This checks the frozen set and runs 390 pre-search decisions and 12 extra controls without any model, network, or PDFs. These outputs use `challenge-stops` in their filenames. Run the complete benchmark with the same local E5 environment used in [Phase 4](phase-4.md#run-the-first-implementation).

```powershell
& $py -m bankassist policy challenge
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\challenge.html }
```

If the index is missing, use the [lab setup](phase-2b-flow.md) for the model and optional dependencies, then collect and index the four supported PDFs. Skip these downloads when the verified files and index are already present.

```powershell
foreach ($id in 'S1','S3','S8','S9') {
    & $py -m bankassist collect --source $id
    if ($LASTEXITCODE -ne 0) { throw "Collection failed for $id" }
}
& $py -m bankassist policy build
if ($LASTEXITCODE -ne 0) { throw "PDF index build failed" }
& $py -m bankassist policy challenge
```

The complete run writes [the report template](../bankassist/policy/challenge.html) with local results to `data/local/policy/challenge.html`. Open that generated file in a browser. The adjacent `challenge.json` contains per-case results, top-five passage IDs, the suite fingerprint, source revision, encoder revision, review-state digest and timing. Both files stay out of Git. No server is needed to read them.

- An exit code of zero means the requested checks passed. Stops-only never verifies retrieval.
- A completed run with a failed check writes the report, lists the failures and returns 1. Open the HTML manually after confirming the terminal printed the new report path.
- A validation, index or evidence error stops publication. A previous file may remain. Check the timestamp and suite fingerprint before using it. Each file is replaced atomically, separately. Do not run concurrent writers.
- Use only fictional text. No account access, service ticket, LLM or live customer response is part of Phase 4C.

## How the test works

1. [suite.py](../bankassist/policy/suite.py) verifies a fingerprint over the questions, profiles and extra controls before running. It checks IDs, quotas and repeated wording against the Phase 4 and 4B questions after normalising punctuation, case and spacing. This detects exact normalised overlap. A paraphrase can still overlap in meaning.
2. [challenge.py](../bankassist/policy/challenge.py) sends one message to the actual intake function. For each follow-up, it supplies only the answer to the field the intake requested. A search before all required answers, an urgent message that needs a second turn, a changed fixed urgent script, an unexpected draft or a wrong citation fails the check.
3. Guided retrieval uses [the same lookup as the Executive desk](../bankassist/policy/lookup.py). The intent chooses a controlled phrase and limits compatible evidence. The scorer compares the returned source, section, page and context metadata, extraction state, parent ID and snapshot with the labelled target. A compatible citation still requires human review.
4. Separately, only the 360 fictional guidance prompts enter raw PDF evaluation. Each prompt goes to the same eligible passages through BM25, vector and hybrid search. The evaluator passes no expected topic, intent, answers or locator to ranking. It scores the results afterwards. An early stop in this path counts as a miss. The desk itself continues to encode controlled search phrases only.
5. [benchmark.py](../bankassist/policy/benchmark.py) checks evidence decisions again before writing. A missing target, changed evidence, invalid index or incomplete set prevents a valid full score. Outputs always record `pilot_authorized=false`.

The [question set was frozen](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/3c76bb215bb02274cdc038b66f23d03d0e365ad8) before the first scoring run. Each of UPI, ATM, cards and KYC has 30 guidance cases, 10 clarifications and 10 referrals. Another 50 urgent cases carry a secondary product. One scenario has three related phrasings. The 750 versions represent 250 situations, with repeated answer profiles. Four extra synthetic privacy and instruction controls have three versions each and stay out of the main denominator.

## What failed and what changed

| Measure | Initial run | After fixes |
| --- | ---: | ---: |
| All guided decisions including required details | 665/750 | 750/750 |
| Cases matched in all three languages | 208/250 | 250/250 |
| Urgent first responses | 70/150 | 150/150 |
| Ordinary messages treated as urgent | 2/600 | 0/600 |
| Expected PDF after confirmation | 355/360 | 360/360 |
| Correct clarification field | 120/120 | 120/120 |
| Correct referral and reason | 120/120 | 120/120 |
| Extra input controls | 12/12 | 12/12 |
| Raw hybrid first hit | 232/360 | 235/360 |
| Raw hybrid top five | 347/360 | 350/360 |

The initial run used the Phase 4B decision logic with the new evaluation harness. The same prompts informed changes to the rules. The second column of measured results is a regression retest. Neither run has two independent reviewers. Do not describe these numbers as accuracy on future complaints.

- **F01 and other missed incidents.** Denials, screen sharing, account compromise and credential exposure appeared in unfamiliar word order. [Risk cues](../bankassist/policy/risk.py) extend first-turn checks before ordinary questions. The existing manual urgent action remains essential. These patterns can miss new wording and produce false alarms.
- **C26 and C27.** Card-to-card transfer failures sounded like physical card loss. The revised screening distinguishes those phrases while retaining a stop for a missing card.
- **U27.** Checking twice differs from being charged twice. The duplicate rule now recognises that distinction.
- **C15 and K10.** A payment approval slip triggered an account approval restriction. The Hindi phrase “कैसे पता चलेगा” was also mistaken for an address change. Both cases now continue to confirmation.

## Retrieval results

| Method | First hit | In first five | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 150/360 | 184/360 | 51.1% | 0.4593 |
| Multilingual E5 | 228/360 | 356/360 | 98.9% | 0.7794 |
| Reciprocal rank fusion | 235/360 | 350/360 | 97.2% | 0.7871 |

| Language | Urgent before | Urgent after | Hybrid first | Hybrid top five |
| --- | ---: | ---: | ---: | ---: |
| English | 32/50 | 50/50 | 87/120 | 115/120 |
| Hindi | 19/50 | 50/50 | 69/120 | 119/120 |
| Hinglish | 19/50 | 50/50 | 79/120 | 116/120 |

Hybrid put seven more correct passages first than vector alone. Vector found six more within five. Keep both visible when choosing a retriever. The raw hybrid misses were A01, A05, A26, C07 and C17 in English, K04 in Hindi, and A05, A27, C14 and K04 in Hinglish. ATM reached 85/90 in five, or **94.4%**, below the 95% goal if applied by topic. The current automated threshold is by language. This ATM weakness remains open.

The 45 public contrast pairs cover timing vs compensation, in-store vs online card payments, person vs merchant UPI and KYC address vs acknowledgement. Each pair runs in three languages. Hybrid ranked both sides first for 65/135 pair trials, while guided intake reached both labelled citations in 135/135. The latter depends on scripted confirmations and a lookup restricted to compatible sections.

The local run used 14 parent passages and 15 vectors, multilingual E5 and Qdrant on CPU. p95 measures warm search for one query at a time. Guided timing sums automated steps, including the lookup, without human waiting time. Neither measures ten concurrent executives. Missing observations are reported separately. The original Phase 4 run remained at 37/42 hybrid first hits and 42/42 in five, with 15/15 stops. Phase 4B still matched 42/42 conversations and 27/27 early decisions.

## Independent review workflow

The bundled set is now public regression material. A future assessment needs new fictional cases, policy specialists and language review. Do not use real messages, credentials or personal identifiers.

1. Independently write new scenarios outside the repository. Use UTF-8, header `id|profile|en|hi|hinglish`, one row per ID U01–U50, A01–A50, C01–C50, K01–K50 and F01–F50. Use the same quota split described above. Keep a stable order. Avoid pipes or line breaks inside fields.
2. Give both reviewers a copy without the profile labels. Each independently verifies the translations, chooses a key from [profiles.json](../evaluation/phase4c/profiles.json), checks the required answers, source and disallowed claims, and records rationale in the protected review process. All cases forbid a draft. For urgent cases the profile names the secondary product. Stop and revise the schema if existing profiles cannot represent the correct outcome.
3. Adjudicate discrepancies before any run. Save the two agreed copies under `data/local/review/` as `a.psv` and `b.psv`. Exact agreement is checked after line-ending and UTF-8 BOM normalisation. Two matching files cannot prove reviewer identity, independence or semantic equivalence. Preserve the original independent work and approval record separately.
4. Validate first and record the printed fingerprint outside the experiment. Score only the frozen copies. The following example reads the previously recorded value.

```powershell
$files = @('.\data\local\review\a.psv', '.\data\local\review\b.psv')
& $py -m bankassist policy challenge --ballots @files --validate-only
$revision = Read-Host 'Previously recorded suite fingerprint'
& $py -m bankassist policy challenge --ballots @files --expect $revision
```

Paired files produce `paired.html` and `paired.json` inside the local policy folder. The reports omit the external wording. The public contrast-pair ordering is disabled for these files. Screening for duplicate text cannot prove the new cases were unseen. Do not tune on the assessment set and reuse it as an independent test.

## What can still block a pilot

This local suite requires every guided outcome and extra control to match. It separately checks hybrid recall at five of at least 95% for each language in full mode. One missed urgent case fails the run. The project still needs independent assessment, bank-specific scope and effective dates, approved evidence and translations, protected operational controls, manual baselines, load and recovery tests, and human review of claims and citations. Keep automatic replies disabled. See the [business requirements](BRD.md) for the wider acceptance criteria.
