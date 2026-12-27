# Phase 4E · Does better ranking survive a change of wording?

**26 December 2026 · Local research · Trial remains optional**

[Hands-on Python lesson](learning/14-ranking-trace.md) · [Previous comparison](phase-4d.md) · [Implementation](../bankassist/policy/audit.py) · [Tests](../tests/test_audit.py)

Phase 4D placed all 360 familiar targets first, then missed first place on nine of 48 differently worded questions. Eight were ranking errors. The ninth asked for the payment type before searching. Those outcomes require different responses. We should improve the vocabulary while preserving clarification when a channel is unclear.

The public experiment tests a proposed change. The private workflow lets two reviewers evaluate fresh fictional cases later. There are no independent reviewer results in this release.

## Run the experiment

In the existing BankAssist-Study PowerShell terminal, preserve unsaved work, especially local notes in `GPT.md`. Stop the desk with Ctrl+C before opening the same Qdrant index. Skip the pull if already up to date. If Git cannot fast-forward, inspect the edits before proceeding.

```powershell
git status --short
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw "Check the working tree before continuing" }
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_ranking.py tests/test_audit.py
if ($LASTEXITCODE -ne 0) { throw "Check the failed tests" }
& $py -m bankassist policy audit
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\audit.html }
```

Use the existing E5 cache, optional lab dependencies and verified PDF index. The audit does not start Qwen or the cross-encoder, download weights or require a web server. If Ollama is already running Qwen and RAM is tight, `ollama stop qwen2.5:3b` can free the model's memory. For a stale index use `& $py -m bankassist policy build`. See [Phase 4C setup](phase-4c.md#run-on-windows) if any pinned files are missing.

A completed comparison with failed engineering checks still produces a report and returns exit code 1. An input error or interrupted run can leave the previous report in place. Check the printed output and report timestamp before opening an older file. The local HTML links to the exact JSON file under `data/local/policy/audits/`. These files stay outside Git. Review local retention before using any private materials.

## How the comparison works

```mermaid
flowchart TD
    Q[Choose a test set] --> P[Public development sets]
    Q --> V[Two private votes per case]
    V --> D{Labels agree?}
    D -->|No| R[Resolve disputed IDs]
    R --> F[Freeze and verify inputs]
    D -->|Yes| F
    F --> G[Replay guided safeguards]
    P --> G
    G --> S{Can this query search?}
    S -->|No| T[Count and inspect stop]
    S -->|Yes| E[One eligible E5 result list]
    E --> B[Default Phase 4D vocabulary]
    E --> C[Trial vocabulary]
    B --> M[Grade both orders]
    C --> M
    T --> A[Review changes and warnings]
    M --> A
```

The guided harness separately exercises the current intake path on the main suite and the additional controls. Only the guidance questions and optional public probes enter the paired ranking comparison. Each search checks for urgent, sensitive, conflicting and underspecified input before E5. Confirmed desk facts and expected answers never enter the raw ranking comparison. Stopped queries remain in the denominator for first hits and recall. The time summary excludes stops.

[The trial](../bankassist/policy/trial.py) supplements a few expressions, including requests to open a dispute, unanswered complaints, dates, browser checkout, card transfers and KYC receipts. It changes BM25 expansion and the document concept bonus. The dense query, eligibility, E5 order, weights and limits stay fixed. A trial via `policy search --method trial --explain` has no effect on the default `ranked` search or the Executive desk.

## Read the results

The 24 December 2026 run used [the first Phase 4E revision](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/a99d6d02fb1d37e4ce929b5d660b3e4ba36362c8). A later [startup change](../bankassist/lab/models.py) calls [the ONNX Runtime telemetry opt-out](https://onnxruntime.ai/docs/api/python/api_summary.html#onnxruntime.disable_telemetry_events) before creating a model session. Tests simulate success, failure and an unavailable setting. A 27 December 2026 rerun on [the later revision](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/1f27810a7c464f609fe25790d3ebf41087f8254b) used real E5 with network socket creation blocked for the Linux audit process and reproduced the public scores. Verify network isolation separately before any sensitive use. A runtime setting alone cannot establish that every dependency stays offline.

Four locally verified RBI snapshots yielded 14 eligible passages. This Linux CPU run peaked at 622.4 MiB for the benchmark process. It does not measure total Windows memory, concurrency or production latency.

| Fictional set | 4D first | Trial first | Trial within five | Trial MRR@5 | All three first, 4D to trial |
| --- | ---: | ---: | ---: | ---: | --- |
| 120 regression scenarios | 360/360 | 360/360 | 360/360 | 1.0000 | 120 to 120 |
| 16 development scenarios | 39/48 | 47/48 | 47/48 | 0.9792 | 8 to 15 |
| 12 additional stress scenarios | 22/36 | 26/36 | 33/36 | 0.7926 | 5 to 7 |

- **Regression**. We preserved 360 first hits. The separate guided evaluation matched 750/750 scripted outcomes, including 150 urgent cases, and 12/12 extra controls. These are mapped decisions and citations. The experiment generates no policy answers.
- **Development**. The [48 versions](../evaluation/phase4d/phrasing.psv) informed the vocabulary. All eight lower-ranked targets moved to first. X11 in Hinglish still requested clarification. Improving rank one left top-five coverage unchanged.
- **Stress probes**. We wrote [36 additional versions](../evaluation/phase4e/probes.psv) after choosing the trial vocabulary. We left those rules unchanged after scoring. Four versions gained first place. Seven remained below first and three P09 versions asked for clarification. The three translations describe the same scenario. Only seven of the twelve scenarios ranked first in every language.

The stress results missed the main engineering targets of 85% first hits, 98% recall in five and 0.90 MRR@5. The report highlights these diagnostic warnings separately. The engineering checks fail if the main set misses those thresholds, if any main language or topic falls below 95% top-five recall, if guided decisions or input controls fail, or if any evaluated set loses an existing first hit or top-five hit. Passing regression checks leaves `pilot_authorized` and `trial_promoted` false.

**Review P02 before changing the vocabulary.** The query mentions a refund timeline but asks about compensation. A rule triggered by “deadline” can favour timing. **Review P09 separately.** A transfer to a flatmate may need a payment-type confirmation. Removing the question could improve a score while compromising the intake procedure. These examples are now public and belong outside the next independent assessment.

## How two reviewers use the private workflow

Use only fictional wording. These commands create no external accounts, authenticate no reviewers and send no messages. The institution must arrange the independent review, document source applicability and protect the original votes and rationale separately.

1. Run `& $py -m bankassist policy audit --kit` once to create `data/local/review/blank.psv`. An existing file is preserved. Fill the English, Hindi and Hinglish columns with fresh scenarios. Leave `profile` blank. Use UTF-8 and avoid embedded pipes and newlines.
2. Give each reviewer an identical unlabelled copy. Each independently chooses a profile from [the controlled definitions](../evaluation/phase4c/profiles.json) for every ID after checking the evidence and translations. Keep the originals as `a.psv` and `b.psv` locally. Use the [250-scenario quota](acceptance-tests.md#independent-test-design). If the set cannot express the intended outcome, stop and revise its design.
3. Validate the two sheets. The program reconciles rows by ID, validates wording and labels, rejects repeated or known public questions and detects some simple copies with a word added. These checks cannot establish semantic independence. Disagreement lists contain IDs only.
4. For disputes, record the adjudicated outcomes in a third file with header `id|profile|reason` and exactly one row for every disputed ID. Allowed reasons are `intent`, `route`, `source` and `translation`. An illustrative row is `A01|timing|intent`. Keep the full reasoning with the reviewers. If wording needs correction, obtain both reviews again. Never manufacture agreement by overwriting the original votes.
5. Save the fingerprint independently of the run. It covers the reconciled suite, original votes, resolutions, evidence snapshot, local extraction decisions, Python source, model revision and recorded environment. The code recomputes these inputs before publishing. Record and investigate any difference before authorising a new experiment.

```powershell
$files = @('.\data\local\review\a.psv', '.\data\local\review\b.psv')
$options = @('--ballots') + $files
# Only when there were disputes, include this option in both commands.
# $options += @('--resolve', '.\data\local\review\resolutions.psv')
& $py -m bankassist policy audit @options --freeze
if ($LASTEXITCODE -ne 0) { throw "Review the sheet errors first" }
$frozen = Read-Host 'Previously recorded Phase 4E experiment fingerprint'
& $py -m bankassist policy audit @options --expect $frozen
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\paired-audit.html }
```

The private path omits the two public wording sets and uses the fixed safety controls. Exported audit results contain IDs, method outputs, counts, review codes, timing and fingerprints. The private prompts and names are excluded. These files still need access controls. Fingerprint checks detect changed inputs but cannot establish reviewer identity, enforce one-time use or replace a protected assessment process.

## Decision and next work

Keep the default method. Review the remaining errors by intent and language. Obtain fresh, independently labelled cases, review document validity and resolve the scope of the proposed pilot. A production service still needs access control, input privacy validation, operational monitoring, load and recovery tests and explicit institutional approval. Local Qwen wording experiments should remain isolated from live cases.
