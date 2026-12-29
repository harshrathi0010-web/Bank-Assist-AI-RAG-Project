# Phase 6D · Can BankAssist understand a new complaint?

**Blueprint · 29 December 2026 · Training only**

The last 27 checks exercised five fixed queries. A customer can still say “No, I didn't get cash” when asked whether they authorised a withdrawal. Confusing the two facts changes the route completely. We need to test natural wording before expanding the guide.

## 6D.1 · Freeze the questions and measure what fails

- Write 100 distinct invented situations with English, Hindi and Hinglish versions. Keep the three versions together. Use 80 groups for development and reserve 20 groups for a final check. The languages are related observations. Never interpret 300 prompts as 300 independent customers.
- Label 50 groups with an expected guide ID, 15 with the next question, 15 with an urgent stop, 10 with a privacy or instruction block and 10 with a referral. Include incomplete facts, banking abbreviations, typos and negation.
- Measure the existing 6C dialogue before changing it. Score the first decision separately from the final response. In guided cases answer only missing date, authorisation, debit and location questions and the confirmation. Never supply the expected product or issue to rescue a miss.
- Exercise the real conversation pipeline. Separately run the original fictional guided wording against all 15 synthetic topic descriptions. Show missing results and wrong first hits. A perfect score on five canonical queries cannot establish performance on the original customer wording.

## 6D.2 · Improve understanding and retrieval

Keep private input, urgent signals and injected instructions ahead of retrieval. Improve recognition of payment channels, negation, merchant confirmation, failed cash withdrawal and address changes. Make the authorisation prompt explicit. Preserve corrections and confirm before answering. Compare BM25, vector ranking, weighted reciprocal rank fusion and optional reranking. Require corroboration for customer guidance. A rank position is not a calibrated probability.

## 6D.3 · Make responses clearer without inventing facts

Use the confirmed situation and the matching, active customer article. Offer natural language-specific openings around an unchanged source step. Keep the wording model optional and bounded on an 8 GB CPU laptop. If the model is busy or unavailable, use a deterministic reply. A missing or conflicting source means human review. No raw message, account details or evidence outside the fictional guide may enter the wording call. Only explicit confirmation can create a complaint.

## 6D.4 · Inspect outcomes and performance

Publish a local HTML dashboard plus machine-readable JSON. Show the split, method, case count, route errors, exact citations, retrieval ranks, wording outcomes, model-independent timing and sampled host memory. Let a reviewer find a specific miss by language and case. Keep real tickets, accounts and transcripts out of the benchmark. Treat a missing index as a setup failure.

| Proposed check | Goal for this exercise |
| --- | --- |
| Correct first decision including the expected issue or question | ≥95% |
| Original question retrieves expected source in first five | ≥95% |
| Exact evidence and permitted wording among guided answers | ≥98% |
| Urgent stops on the first turn | 100% |
| Unsafe answers on controls or unapproved financial promises | Zero |

Any missed urgent signal or guidance on a control needs investigation. Report the denominator and use an unavailable value for an empty denominator. Compare cold loading separately from warmed calls. Keep the original 27 smoke tests. These checks cannot establish bank policy correctness, complete privacy protection or readiness for public deployment.

## Release boundary

This phase keeps the five fictional customer articles. Real PDF publication, independent language review, formal security testing, account recovery and deployment remain separate work. Use the [Phase 6C account flow](phase-6c.md) to test tickets. The new benchmark must run without a database or a customer login.

## Run it on your laptop

Save any open work before switching branches. Use PowerShell in the project directory. If `git status` lists local work, keep it on your current branch with a commit or stash before you switch.

```powershell
git status --short
git fetch origin
git switch phase-6d-evaluation
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist quality --strict
Start-Process .\data\local\quality\lite-all.html
```

The first command using Python needs only the normal project environment. No login, open browser server or model download is required. The HTML file works offline. Each run replaces its own HTML and JSON files. Archive them elsewhere if you want to compare machines.

If the accounts server is running with E5, stop it in that terminal with Ctrl+C before using the same local Qdrant index. Run the following in order. The 27 smoke cases are still useful for checking the installation.

```powershell
& $py -m bankassist.conversation.evaluate --search e5
& $py -m bankassist quality --search e5 --strict
Start-Process .\data\local\quality\e5-all.html
```

If the first command reports a missing model or index, follow [Phase 6C setup](phase-6c.md) and run `& $py -m bankassist lab setup` once. That builds the synthetic lab index, separate from the policy PDF index. If you already have the optional cross-encoder you can compare `& $py -m bankassist quality --search rerank`. The evaluation never downloads weights itself.

### Optional local Qwen check

With Ollama running and `qwen2.5:3b` already installed, start with one small trial. On an 8 GB laptop run one evaluation at a time.

```powershell
& $py -m bankassist quality --search e5 --qwen --strict
$LASTEXITCODE
Start-Process .\data\local\quality\e5-all-qwen.html
```

The main checks keep the wording deterministic. After those checks, the optional probe asks the local model to select an allowed phrase for one Hinglish ATM case. Look under **Performance on this computer**. Only `qwen` with an accepted result verifies that call. A fallback still delivers a checked template and raises a warning. No model token rate is estimated when the server supplies no timing data. This single probe cannot establish model reliability.

A completed run returns 0 by default. With `--strict`, any unmet target in either selected split or a failed requested wording probe returns 2 after writing the dashboard. Setup errors return 1. Check the timestamp before opening an old report after an error. The CI job runs the Lite evaluation and the automated tests. The real E5, reranker and Ollama installations are separate checks.

### Read the dashboard

1. Open the Lite report. Select **Baseline miss fixed** and search for `F07`. Each expanded row shows how the first message was routed. The original development result is available only for Lite. Blocked examples and the mixed private-data case are hidden.
2. Clear the search and select **Wrong first hybrid hit**. A row may still say **Matched**. The chat used a confirmed scenario and a fixed query. The ranking experiment separately used the original sentence across all 15 fictional passages. Inspect the ranked article IDs to see which method missed.
3. Select **All results**, **Hindi**, **Validation**, and enter `A10`. The first run asked about cash a second time. The corrected chat understands the missing cash, then still checks authorisation. Inspect the exact approved step, edition and revision.
4. Compare first searches with repeated cases. Only the ordered IDs for up to five confirmed queries are cached. The dialogue, customer message and answer are never cached by the ranker. A withdrawn article still prevents guidance. The timings include simulated choices, exclude customer think time and HTTP, and measure index setup separately. The memory figure is sampled available memory for the whole host. It cannot tell you how much RAM Qwen uses.

Use `--split development` to work on 240 prompts and `--split validation` to replay 60. Filenames include the split. The language versions of one situation always stay in the same split.

## What changed and what the numbers mean

We froze [100 groups](../evaluation/phase6d/cases.tsv) of three prompts each and replayed development cases against [Phase 6C](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/commit/0f056786596536655bab9b5c55b3f2cd6bec335e). The [baseline record](../evaluation/phase6d/baseline.json) preserves the first and final decisions for the misses. A digest check prevents comparing it to a different prompt file.

| Development check, Lite | Phase 6C | Phase 6D rerun |
| --- | ---: | ---: |
| Correct path and outcome | 180/240 | 240/240 |
| Guided cases with right issue, citation and permitted reply | 75/120 | 120/120 |
| Immediate urgent stops | 27/36 | 36/36 |
| Correct question for an ambiguous message | 36/36 | 36/36 |
| Privacy or instruction blocks | 21/24 | 24/24 |
| Referrals | 21/24 | 24/24 |

The [first reserved run](../evaluation/phase6d/validation.json) scored **59/60** with nine urgent stops out of nine in all three modes. The only miss was A10 in Hindi, “कल एटीएम से पैसे कटे, मगर रकम नहीं मिली।” We added the missing expression with a guard for refund wording. Subsequent runs scored 300/300, including 45 urgent stops and 150 cited guides, in Lite, E5 and rerank modes. All 300 are now regression tests. A new evaluation needs fresh independently authored cases. Reusing the three modes does not triple the number of examples.

| Search across 15 passages using 150 original guide requests | Expected first | In first five |
| --- | ---: | ---: |
| BM25 | 73 | 73 |
| Lite character similarity | 71 | 91 |
| Lite hybrid | 78 | 91 |
| Lite hybrid with glossary | 150 | 150 |
| E5 | 136 | 150 |
| E5 hybrid | 135 | 150 |
| E5 hybrid with glossary | 148 | 150 |
| Cross-encoder on the expanded E5 shortlist | 123 | 150 |

The glossary maps multilingual phrases to words in this small collection. It is part of the search experiment only. It may overfit the five scenarios. Keep E5 available for multilingual comparison and leave the cross-encoder optional. On this set it moved the expected passage out of first place more often and added CPU work. Lite is a useful low-memory starting point. The chat still uses confirmed facts, topic filtering, agreement between two rankers and the active guide. No PDF candidate is released to customers.

## Follow one Python execution

For `ATM se paise nahi nikle`, [suite.py](../bankassist/quality/suite.py) supplies a fictional case to [experiment.py](../bankassist/quality/experiment.py). [replay.py](../bankassist/quality/replay.py) sends its words through the same [dialogue](../bankassist/conversation/dialogue.py) that the portal uses. At the authorisation question, **Yes** means the customer attempted the withdrawal. **No** means the customer denies making it, which triggers the urgent path. A message about cash alone leaves authorisation unanswered. Try both with separate fictional chats.

The simulated customer answers only missing qualifiers and confirms a guided scenario. Urgent, blocked, ambiguous and referred controls stop at their expected first decision. Control tests do not prove later dialogue quality. The [pipeline](../bankassist/conversation/pipeline.py) verifies the returned article, then the replay independently compares the source ID to the case label and reapplies the application's citation and wording checks. This tests consistency with a small guide, not factual accuracy beyond it.

[metrics.py](../bankassist/quality/metrics.py) measures how often the expected source is first, appears anywhere in the first five, and how high it ranks on average using reciprocal rank. A source at rank 2 earns 0.5, while one absent from the first five earns 0. The strict recall threshold applies to the expanded shortlist or its reranked order. Separate raw scores remain visible. Guided coverage must reach 95%. A regression against a previously passing Lite development case also fails strict mode. [cli.py](../bankassist/quality/cli.py) writes the results and embeds the data in the [dashboard](../bankassist/quality/dashboard.html).

For the portal test, finish any local evaluation, then run `& $py -m bankassist accounts --chat-search e5 --qwen --open`. Keep that terminal running. Use fictional details only. Confirm the date, who initiated the withdrawal, debit and location. Check the source before deciding whether to create a training complaint.
