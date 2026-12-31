# Phase 6E.4 · Does Qwen improve a follow-up enough to justify the wait?

**31 December 2026 · Offline staff evaluation**

[Phase 6E.3](phase-6e3.md) can use a fixed template or let Qwen choose between two allowed follow-ups. The model can pick exactly the template you would have received immediately. This experiment separates three questions.

1. Does each case still produce the expected source, language, scope and two approved wording options?
2. How long does selection take on this computer, and how often does it work?
3. When Qwen chooses the alternative, which question does a reviewer prefer?

No customer-facing feature is enabled. This command uses only invented cases and simulated approval decisions. It never opens your account database or writes to the source register.

## Try the review without a model

Preserve any local edits before switching branches. Use PowerShell in the project directory.

```powershell
git status --short
git fetch origin
git switch phase-6e4-draft-evaluation
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist draft-quality --strict --open
```

The default uses Lite and a tiny set of fictional extracts. Expect **9/9 wording pairs**, **20/20 withholding controls**, and **Qwen off**. The two options come from running the template and deliberately selecting the other allowed pattern. Neither requires Ollama. If your browser does not open, run

```powershell
Start-Process .\data\local\quality\drafts\lite-fixture-off.html
```

In **Review drafts**, read the source excerpts and both follow-ups. Check the language, whether the question would clarify the current outcome and whether it avoids unsupported claims. Choose **Prefer A**, **Prefer B**, **Both work** or **Neither works**. Use **Next unrated** until you finish. **Finish & reveal** shows which option is the template and which, if any, Qwen picked. **Export ratings** saves the structured votes, case IDs and run identifiers without copying the reply text. Ratings stay in the page and disappear on refresh. Anyone with the underlying JSON can inspect the labels, so this is a lightweight review aid.

## Compare with local Qwen

Stop the accounts server before using E5 so only one process uses the local index. On an 8 GB laptop, start with the single Hinglish ATM check. Start Ollama first. Use the existing model and the [verified PDF collection](phase-6e1.md).

```powershell
ollama list
& $py -m bankassist draft-quality --pdf --qwen --strict --open
```

**Qwen selections 1/1** means the local model returned an accepted choice. **0/1** means inspect the **Latency** tab before running more cases. If you have already prepared the [E5 index](phase-6c.md), try the full comparison.

```powershell
& $py -m bankassist draft-quality --pdf --search e5 --qwen-all --strict --open
```

Omit `--search e5` to keep Lite. Omit `--pdf` to keep the fictional fixture. No command downloads a model. The nine calls run sequentially and request immediate release, as in the portal. Search closes before model measurement. A low memory sample below the existing 768 MiB reserve skips the remaining calls. An unavailable endpoint or a result outside the baseline stops further attempts. The denominator still includes every planned selection. This is a best-effort memory check. It cannot guarantee that a model will fit.

## Read the numbers

| Measure | What it means |
| --- | --- |
| Wording pairs | Three payment scenarios × English, Hindi and Hinglish. Both strings, the issue and the domestic scope must match. |
| Controls | Twenty fictional cases must stop for the expected reason. See **Controls** for missing facts, mismatched bank, stale approval and damaged evidence. |
| Qwen selections | Accepted local choices divided by planned calls. Skipped, unavailable and invalid calls cannot improve this score. |
| Retrieval and context | Time for the scope, evidence filter, retrieval and context builder using preloaded inputs. |
| Template assembly | Time to assemble the fixed reply from a prepared context. |
| Qwen p50 and p95 | Median rank and 95th percentile of accepted selection times, including local transport and validation. Failed attempts have their own row. An empty sample has no percentile. |
| Load and tokens/s | Ollama server counters when present. The first call is not necessarily a cold start. |
| Reviewer preferences | Identical choices are counted separately. Only different choices can show a preference for Qwen over the template. |

For a small sample, p95 is the slowest accepted call. A single call helps check wiring. It cannot establish production latency. The dashboard lists source preparation, search setup and host memory separately. The measurements exclude browser rendering, live database access and the portal's repeated PDF checks.

You may add `--max-p95-ms 30000` to a Qwen command to test a **hypothetical** 30-second budget. No default latency target has been set. With `--strict`, a failed comparison, unexpected control, incomplete model run or missed budget exits with code 2 and still produces a diagnostic report. An input or setup failure exits with code 1. Each successful report write replaces that mode's HTML and JSON under `data/local/quality/drafts/`. Check the timestamp before using a previous file.

## Follow the code

1. [CLI](../bankassist/quality/draft_cli.py) parses the options and saves the report locally.
2. [Cases](../bankassist/quality/draft_cases.py) supplies fictional facts and in-memory decisions. `--pdf` checks the actual three S1 rows before and after the run, including missing and withdrawn extractions. A changed fingerprint stops publication. The real portal still requires its own independent approvals.
3. [Benchmark](../bankassist/quality/draft_benchmark.py) uses the portal's eligibility filter, ranker, context builder and composer. [Expected strings](../evaluation/phase6e4/wording.json) freeze the [6E.3 implementation](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/0d957037b3647b16098beee6ac28681b3cead53c) for regression testing. Review changes to these strings explicitly. They are not independent human labels.
4. [Review page](../bankassist/quality/draft_review.html) shuffles A and B per case, records local ratings and displays measured outcomes. The [tests](../tests/test_draft_quality.py) cover missing evidence, malformed responses, skipped work, metrics and output safety.

## Development checks and remaining work

Both Lite and E5 passed all nine pairs with the verified S1 rows, and all 20 synthetic controls passed. The comparison UI was exercised on desktop and mobile widths with a text-free ratings export. Simulated Ollama responses exercised successful selection and comparison. Live Ollama was unavailable here. The failed request produced a warning and no Qwen latency figure.

Next, collect independent ratings and live timings on the intended device. Review every **Neither works** and every source mismatch before considering broader use. These familiar cases cannot estimate general accuracy or establish permission to send replies.
