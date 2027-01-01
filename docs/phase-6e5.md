# Phase 6E.5 · Faster local drafts and a fair comparison

**1 January 2027 · BankAssist training workspace**

An executive reviewing an ATM complaint already has two permitted follow-ups. Rewriting the full question on a CPU wastes time if the only decision is which one to use. Opening the same evidence repeatedly also used to decode the same PDFs on every check.

The goals are to make both options available immediately after verification, reduce model and PDF work, and measure whether asking Qwen helps. The [6E.4 wording baseline](../evaluation/phase6e4/wording.json) remains unchanged. A model choice gives no permission to send a reply.

## Quick start on Windows

Save your editor changes first. If the accounts server is running, stop it with Ctrl+C before switching branches. Keep any local changes you need. In PowerShell in BankAssist-Study, run

```powershell
git status --short
git fetch origin
git switch phase-6e5-fast-drafts
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist draft-quality --strict --open
```

The first command after setup checks nine wording pairs and twenty withholding cases using fictional inputs. The dashboard opens from disk. No database, model or server is required. No new packages are required on a working 6E.4 installation.

To compare the two Qwen requests on your own CPU, start Ollama and use your existing `qwen2.5:3b`. Close heavy apps first. In the same terminal run

```powershell
ollama list
& $py -m bankassist draft-quality --pdf --compare --strict --open
```

This tries one compact and one full request for the same Hinglish ATM case. The repeat lookup is a separate measurement. If the verified S1 PDF is missing, omit `--pdf` for a fixture run or restore the [local collection](collection.md). The two modes are labelled separately. If the browser stays closed, open the HTML path printed by the command. The PDF sample file is `data/local/quality/drafts/lite-verified-pdf-sample-compare.html`.

For a fuller comparison, the following optional run tries up to 18 sequential model calls. Let it finish before starting another local model job.

```powershell
& $py -m bankassist draft-quality --pdf --compare --qwen-all --strict --open
```

Add `--search e5` to test your prepared local vector index. Stop other users of the index first. Use `--qwen` or `--qwen-all` without `--compare` to time only compact selections. A setup error exits with code 1. A missed check under `--strict` exits with code 2 and leaves a diagnostic report. Check the report timestamp after any error.

## Read the results

| Dashboard field | What to check |
| --- | --- |
| Wording pairs and Controls | Expect 9/9 and 20/20. The test covers three issues in English, Hindi and Hinglish plus synthetic cases that should stop. |
| Latency → Matched Qwen calls | Compare the same case across full and compact mode. Only two successful calls make a pair. The order alternates across the nine cases. |
| Output tokens, load and round trip | A shorter answer can save decoding time. Loading the model can still dominate the wait. A single pair is a wiring check. |
| Repeat | This measures reuse of a validated choice. It excludes the portal request, PDF scan and new inference. |
| Source preparation and PDF recheck | Compare the first local scan and the final fresh check in `--pdf` mode. |
| Same choice | Agreement tells you whether the two requests chose the same question. It does not measure usefulness. |

In **Review drafts**, rate each pair before **Finish & reveal**. Ask whether the follow-up addresses a missing fact and sounds natural without assuming a refund. Export the ratings before refreshing. Inspect every **Neither works**. Prefer **Use template** whenever the extra model wait brings no clear benefit. A single local run cannot establish production reliability.

## Try the staff screen

```powershell
& $py -m bankassist accounts --chat-search e5 --qwen --open
```

Keep this terminal running. For lighter search, omit `--chat-search e5`. Sign in as the assigned executive and use the [eligible training case walkthrough](phase-6e3.md#try-it-on-windows). Choose **My queue → Start review → Preview PDF evidence**. Check the bank, incident date, source and conditions.

1. Select **Use template** to skip Qwen. Open **Compare other wording** to see the alternative. For example, the shorter ATM question focuses on whether the debit still appears.
2. Close and reopen the evidence. Choose **Ask Qwen**. A successful request shows **Qwen selected the wording**. Repeat within five minutes to see **Reused Qwen selection** if the inputs and approval are unchanged.
3. If Ollama is busy, offline, low on memory or returns an invalid choice, staff can still review the default wording and its alternative. If the source or approval fails verification, the whole draft is withheld. The panel never sends a message or creates an approval token.

## Follow the implementation

1. [Evidence preview](../bankassist/platform/evidence_preview.py) verifies role, ticket assignment, scope, approval sequence, dates, retrieval and evidence again after selection, including manual and cached paths.
2. [Source registry](../bankassist/platform/source_registry.py) owns a process-local [verified page cache](../bankassist/passages.py). Each scan checks the PDF digest and reads the native file. Reuse requires the same catalog entry and byte-identical native pages previously reproduced from the PDF. Layouts, review decisions and eligibility run again. A maximum of 2 MiB of native bytes per reviewed layout is retained.
3. [Draft builder](../bankassist/platform/evidence_draft.py) assembles both allowed responses from the confirmed report and fixed questions. [Ollama](../bankassist/lab/ollama.py) receives the two patterns and fixed context. Compact mode permits only a JSON label with a 16-token output budget. The full reference permits up to 96 tokens. The server expands the label locally and never displays arbitrary generated text.
4. [Selector](../bankassist/lab/selection.py) runs under the existing model lock. It stores at most 64 hashed keys with an expiry and option index. Keys cover the model, workflow, evidence version, language, topic, fixed step and alternatives. Staff PDF keys also include training bank and approval sequence. Entries expire after five minutes even when used. Restarting clears them. Handbook suggestions and fictional customer chat use separate scopes and their existing validation rules.
5. No new call starts if measured available memory is below 768 MiB. Even above this floor, the model may need more memory than the host has available. A transport failure or missing model pauses retries for 30 seconds. The portal still asks Ollama to unload after each call.
6. [Benchmark](../bankassist/quality/draft_benchmark.py) uses a fresh selector per case, checks the repeat result and separates it from inference. [Dashboard](../bankassist/quality/draft_review.html) reports matched results and missing comparisons. It uses fictional decisions and leaves account data untouched.

## Development evidence and remaining work

Lite and E5 with verified PDFs passed all nine pairs and twenty controls. In an isolated timing run on the development host, the first scan of 14 passages took 991 ms. Five repeat scans had a median of 4.59 ms. This measures PDF scanning alone. Reproduce on your device before setting a budget.

The portal and report were exercised in Chromium using test accounts, real local PDF inputs and simulated Ollama replies. An unavailable Ollama produced the expected incomplete comparison. Live Qwen timings and independent preferences are still needed. Keep PDF drafts staff-only while reviewing those results and planning the customer release criteria.
