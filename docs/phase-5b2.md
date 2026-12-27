# Phase 5B.2 · Where does the wait come from?

27 December 2026 · Local performance experiment · Fictional training cases only

The [feedback report](phase-5b.md) tells us whether a reviewer understands the next step. It also shows how long the local model took. If a draft spends 39 seconds in Ollama, we still need to find out how much time went into loading Qwen, reading its instructions and writing its answer. E5 retrieval happens **before** that timer starts.

This experiment measures two ways to avoid repeated setup on a CPU laptop with 8 GB of RAM. It leaves the normal commands unchanged. Qwen still chooses one of three allowed wordings. Python verifies the evidence, supplies the action and keeps the citation fixed. No real customer data, policy PDFs or live banking operations enter the experiment.

## Run it on Windows

In VS Code, back up any unsaved changes, especially `GPT.md`. Save any feedback you want to keep before closing the old page. Stop the review desk with Ctrl+C so it releases the local Qdrant index. In PowerShell, start in the BankAssist-Study project root. Check `git status --short` before switching. Keep your local edits safe if the command lists any files.

```powershell
git fetch origin
git switch phase-5b2-performance
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_performance.py tests/test_qwen.py tests/test_feedback.py
```

The tests use simulated Ollama responses. The next commands use the existing [lab environment and synthetic index](phase-2b-flow.md). No new model or Python package is required if the Phase 5A commands already work. The benchmark does not download weights.

### 1. Check retrieval without Ollama

```powershell
& $py -m bankassist lab benchmark-qwen --language hinglish --retrieval-only
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\performance-retrieval-hinglish.html }
```

Read the card from left to right. It compares the total time for five guides with separate search sessions against the time for the same guides with one shared session. Setup, retrieval, evidence checks and closing the index count toward each total. Each case still gets its own search.

### 2. Compare both modes with local Qwen

Start the existing Ollama application. Check for `qwen2.5:3b` in `ollama list`. Keep the laptop plugged in and avoid other model jobs. Run this when you have several minutes for six sequential model calls.

```powershell
ollama list
& $py -m bankassist lab benchmark-qwen --language hinglish
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\performance-qwen-hinglish.html }
```

The full test includes both retrieval passes, so the first step is optional. File caches and a model already in memory can favour one run. For a second comparison, let the device settle and reverse the order.

```powershell
& $py -m bankassist lab benchmark-qwen --language hinglish --reverse
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\performance-qwen-hinglish-reverse.html }
```

The reverse report still displays separate on the left and shared on the right. `--reverse` also works with `--retrieval-only`. Use `en` or `hi` in place of `hinglish` for English or Hindi and change the file name accordingly.

### 3. Read the dashboard and decide

| What to read | What it means | What to do |
| --- | --- | --- |
| Retrieval · five cases | The whole five-case search batch | If the shared side is lower in both orders, reusing the search session helps this workload. |
| Qwen · first call | One ATM request in each mode | Check Load. A first request can start with Qwen already resident. |
| Qwen · next two, median | The midpoint of the two later round trips for UPI and KYC | Compare both orders. If the report warns about incomplete reuse, leave the default on. |
| Keep and Load | Requested retention and actual server load time | A lower load time on later calls suggests model reuse helped. A request for 15 seconds alone proves nothing about residency. |
| Prompt and Generate | Time processing input and producing output | If these dominate, repeatedly loading the model explains little of the wait. Compare token counts before trying a shorter prompt in a future experiment. |
| Cases with different wording | Qwen chose different allowed openings | Inspect the [blind comparisons](phase-5b.md) for clarity. The action must stay fixed. |
| Min available and Peak used | Physical memory across the whole machine | Keep the ordinary release mode if the laptop starts paging or becomes sluggish. |

For example, if the two later calls take 12 and 18 seconds, their median is 15 seconds. If reuse takes 9 and 11 seconds, its median is 10 seconds. The reduction is `100 × (15 − 10) / 15 = 33.3%`. These numbers illustrate the calculation. Two follow-ups cannot establish a reliable latency percentile.

**A practical choice for 8 GB.** Start with the default. Try the opt-in evaluation below if later calls improve in both orders, the machine stays responsive and there is no memory warning. A faster batch does not imply that one isolated ATM answer will be faster.

```powershell
& $py -m bankassist lab evaluate-qwen --reuse --language hinglish
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\qwen-reuse-hinglish.html }
```

This runs all five guides and five controls. Reopen that comparison later without calling Ollama.

```powershell
& $py -m bankassist lab feedback --reuse --language hinglish
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\lab\qwen-feedback-reuse-hinglish.html }
```

Remove `--reuse` to return to the ordinary comparison and its own feedback page. For an individual template with no Qwen call, run `& $py -m bankassist lab qwen atm-debited --language hinglish --baseline`.

## Follow the Python execution order

1. [The CLI](../bankassist/lab/__init__.py) sends `benchmark-qwen` and the opt-in evaluation to [performance.py](../bankassist/lab/performance.py). `_controls` checks two clarification cases, an urgent fraud case and two referrals. A control that attempts retrieval or changes route stops the run before model work.
2. `_retrieve_pass` stages the debited ATM, person-to-person UPI, merchant UPI, card and KYC cases. In separate mode it opens E5 and verifies the index for each case. Shared mode opens them once. [qwen.stage](../bankassist/lab/qwen.py) checks the route and evidence before building a draft and a restricted wording request. The benchmark stops if the two sets of drafts and requests disagree. The search scope closes before Ollama runs. No previous answer is reused.
3. `_model_pass` sends the same ATM, person-to-person UPI and KYC requests in that order in both modes. [The local Ollama client](../bankassist/lab/ollama.py) requests `keep_alive` values of `0, 0, 0` for immediate release. When memory allows, the second policy requests `15s, 15s, 0`. The last call asks Ollama to release the model. The five-guide evaluation can request retention for its first four calls. Nothing changes the global Ollama configuration.
4. [memory.py](../bankassist/lab/memory.py) reads Windows `GlobalMemoryStatusEx` or Linux `/proc/meminfo` at the boundaries and about every 250 ms. The trial requests immediate release if available memory starts below 3,072 MiB, falls below 768 MiB at a later retention decision or cannot be read at a decision. This disables further retention for that pass. Ordinary inference still runs. These thresholds are experimental. Sampling can miss spikes and cannot prevent paging. Peak used is total physical memory minus the lowest available reading.
5. `qwen.apply_wording` validates the selected pattern and inserts the locked step. Both modes use two CPU threads, a 1,024-token context, a 96-token output limit and temperature zero. A failed model call, a fallback or an invalid draft stops the comparison. The socket timeout is 45 seconds. There is no automatic retry.
6. [performance_report.py](../bankassist/lab/performance_report.py) fills an [offline HTML template](../bankassist/lab/performance.html). Each performance report has a matching JSON file with case IDs, run metadata and timings. It omits prompts and reply text. The separate feedback report includes the fictional drafts so a reviewer can read them. A successful rerun with the same options replaces the corresponding reports. On failure, a previous report may still exist. Check the exit code and completion timestamp.

[Ollama usage metrics](https://docs.ollama.com/api/usage) give durations in nanoseconds. Divide by 1,000,000 for milliseconds. Output tokens per second equal `eval_count × 1,000,000,000 / eval_duration` when both are positive. A dash means a metric was unavailable. The client round trip includes work outside the server stages. See the [chat API](https://docs.ollama.com/api/chat) and [model retention settings](https://docs.ollama.com/faq).

## What we verified

A Linux CPU run used real cached multilingual E5 and local Qdrant on the same five Hinglish training cases. Both orders passed all five controls and returned identical pre-model drafts and wording requests.

| Which ran first | Separate search sessions | Shared search session |
| --- | ---: | ---: |
| Separate | 15.76 s | 2.33 s |
| Shared | 11.28 s | 5.40 s |

Those are five-case retrieval totals. The spread between orders illustrates why a single run can mislead. The full transport, comparison and feedback workflow was checked with simulated Ollama replies. Actual Qwen performance and Windows memory behaviour still need measurement on the target laptop.

[Automated checks](../tests/test_performance.py) cover control routing, evidence disagreement, reuse order, unavailable and low memory, timing conversion, rejected replies and separate feedback files. This sequential experiment cannot establish the [BRD](BRD.md) concurrency targets, policy correctness or readiness for customer use.
