# Phase 5A · Does local Qwen improve a training reply?

27 December 2026 · Optional command-line experiment · Fictional cases only

Consider “ATM se paise nahi nikle”. If the debit is unknown, the next action is a question. If the operator has confirmed a debit, authorisation and the incident date, the training handbook may support a draft. A better opening can make that draft easier to read. It cannot resolve a missing fact or correct a misplaced source.

This experiment compares the original template with a constrained choice by **qwen2.5:3b** on the same evidence. The model chooses among three permitted patterns in English, Hindi or Hinglish. It may select an acknowledgement specific to the issue, a general acknowledgement or the action alone. BankAssist supplies the action, the route and the citation. There is no free-form policy answer, customer input, send operation or automatic approval.

## Try one example in PowerShell

Use the BankAssist-Study project root. If you are still on your study branch, save local work and check `git status --short` first. On a clean working tree run `git fetch origin` and `git switch phase-5a-qwen`. The existing ignored environment and model cache can stay in place. Stop the review desk with Ctrl+C before using the local index.

The earlier [lab setup](phase-2b-flow.md) supplies the E5 model and synthetic Qdrant index. The Ollama client uses the Python standard library. Start the installed Ollama application and check for your existing `qwen2.5:3b` tag. The experiment never pulls weights.

```powershell
$py = ".\.venv\Scripts\python.exe"
ollama list
& $py -m pytest -q tests/test_qwen.py
& $py -m bankassist lab qwen atm --language hinglish
& $py -m bankassist lab qwen atm-debited --language hinglish --baseline
& $py -m bankassist lab qwen atm-debited --language hinglish
```

The 47 automated checks use simulated responses. The last command above is the actual local model check. Look for `route` equal to `guide`, `source` ending in `#atm-01`, `qwen_status` equal to `used` and a measured `model_ms`. Compare `baseline` and `draft`. The action after the opening must be identical. Even if you see a fluent draft, read the status.

| Status | What happened |
| --- | --- |
| `baseline` | The verified training template was requested explicitly. No Ollama call. |
| `used` | Ollama returned an allowed pattern and Python inserted the locked action. |
| `skipped` | The case needed urgent handling, clarification or referral. Look at `reason`. |
| `fallback` | Ollama failed or the response was rejected. The fixed template survived. Read `fallback_reason`. |

A failed Qwen attempt exits with code 1 even when a fixed draft is available. An expected guide that cannot obtain evidence also exits 1. A normal stop exits 0.

## Run a blind comparison

[Optional feedback](phase-5b.md) is available after the five choices. To reopen an existing JSON report without repeating inference, use `lab feedback --language hinglish` for the Hinglish example.

```powershell
& $py -m bankassist lab evaluate-qwen --language hinglish
if ($LASTEXITCODE -eq 0) {
    Start-Process .\data\local\lab\qwen-hinglish.html
}
```

Choose `en` or `hi` to repeat in English or Hindi and change the report filename accordingly. Each run checks five stops before requesting five drafts, one at a time. It stops on the first failed check. A failed run can leave a previous report in place. Check the completion time. Only the HTML and JSON for that language are replaced on a successful run.

1. Read the situation and both replies. Pick A, B, Equal or Neither. The page randomises which side holds the original.
2. After five votes, inspect the identities, source references and round-trip times. The page keeps votes in memory. Download feedback before refreshing if you want to keep a copy.
3. Look for repetition, a less natural translation or an abrupt tone. For each “Neither”, write down what the support executive still needs. A preference on five exercises cannot establish a release decision. If a template reads just as well, consider the added waiting time.

| Command argument | Expected outcome | Ollama calls |
| --- | --- | --- |
| `atm-debited`, `upi-person`, `upi-shop`, `card`, `kyc` | Five different handbook actions with a citation | One per eligible case |
| `atm`, `upi` | Confirm debit or recipient type | Zero |
| `partial`, `billing` | Refer without a draft | Zero |
| `fraud` or any case with `--urgent` | Fixed urgent script | Zero |

## Follow the Python execution order

1. [Lab CLI](../bankassist/lab/__init__.py) parses a fixed case name and language. Existing `lab draft --llm` still runs the older SmolLM2 experiment. Only `lab qwen` and `lab evaluate-qwen` invoke the new client.
2. [prepare](../bankassist/lab/qwen.py) supplies synthetic fields to [assess](../bankassist/lab/intake.py). It checks urgency and missing fields before calling search. Compare `atm` with `atm-debited`.
3. The lab combines BM25 and multilingual E5 over fictional topic cards. It closes the local Qdrant context before the Ollama request. [review](../bankassist/lab/draft.py) requires matching facts and [check](../bankassist/lab/evidence.py) verifies the [demo handbook](demo-handbook.md) version, applicability and fingerprint.
4. [render and locked_step](../bankassist/desk/templates.py) build the baseline and supply the chosen language's fixed action. The CLI does not change what the review desk can approve or copy.
5. [compose](../bankassist/lab/ollama.py) sends one non-streaming request to `127.0.0.1:11434/api/chat`. The user message contains the fictional topic title, language, action and response schema. No original query, form, identifiers, PDF snippets, citations, chat history or tools are supplied. The connection uses a literal loopback address, ignores proxy settings and follows no redirects. Use a trusted local Ollama installation.
6. The schema restricts `reply` to three exact strings. For example, one valid plan for the English ATM case is `{"reply":"Seeing a debit without getting cash can be worrying. [STEP]"}`. The client checks the returned model, completion state, assistant role, unique JSON keys and exact content. A fabricated promise followed by `[STEP]` fails the equality check. The final string comes from local patterns, with Python replacing the one marker. Raw rejected content stays out of the CLI and reports.
7. [evaluate](../bankassist/lab/qwen.py) verifies the expected routes, citations, actions and model participation, then exports the [comparison page](../bankassist/lab/qwen_compare.html). The JSON records successful operation and marks quality as unreviewed.

The integration follows Ollama's [chat API](https://docs.ollama.com/api/chat) and [structured output format](https://docs.ollama.com/capabilities/structured-outputs). For a small CPU laptop, the request asks for two threads, 1,024 context tokens, at most 96 generated tokens, temperature zero and `keep_alive=0`. This favours releasing memory between requests and can increase cold-start time. There is a 45-second socket timeout and a 16 KiB response limit. A socket timeout is not a total end-to-end deadline.

## If it does not work

| Diagnostic | What to check |
| --- | --- |
| `retrieval_unavailable` | Close other processes using the synthetic index. Check `requirements-lab.txt` and `lab setup`. A Phase 4 PDF index alone cannot serve this lab. |
| `ollama_unavailable` | Start the local Ollama application, then retry the single example. |
| `model_or_endpoint_missing` | Check the exact tag with `ollama list` and the local chat endpoint. |
| `timeout` or `ollama_error` | Close memory-heavy apps and try one case. Keep the template if the call is unreliable. |
| `invalid_response`, `incomplete_response`, `oversize_response` or `unapproved_wording` | The client rejected the result. Check structured-output support, keep validation enabled and use the baseline. |

## What we verified

The Linux Python 3.12 lab suite passed 327 tests, including [47 Phase 5A checks](../tests/test_qwen.py). A separate exercise used actual E5 and Qdrant with simulated Ollama responses. Fifteen guide versions reached the adapter and fifteen stop versions bypassed it. The comparison, vote tally and restart were exercised at desktop and mobile widths. Qwen inference, Windows memory consumption, response times on the target laptop and human preferences remain unmeasured.

The [Phase 4E PDF audit](phase-4e.md) remains a separate research workflow. Its trial placed 26 of 36 stress targets first. A separate first-turn exercise missed four of twelve urgent phrasings on the earlier code. The proposed incident-rule changes from that exercise remain outside this branch. This lab accepts no free-text complaints. Before extending generation, resolve those routing and ranking issues, independently evaluate fresh cases, obtain source and translation review, and test the actual deployment environment.
