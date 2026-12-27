# Phase 5B · Is the next step clear?

27 December 2026 · Training feedback available · Further generation experiments planned

A reviewer can prefer the shorter KYC reply and still have no idea how to change an address. The first question in [Phase 5A](phase-5a.md) measured a preference. The new question measures whether a specific reply helped the reviewer understand the next step. Neither score establishes that a banking claim is correct.

## Reopen an existing comparison without running Qwen

Keep the old browser tab open if it contains votes. They exist only on that page and cannot be reconstructed from the project's JSON. Save any unsaved editor changes separately before switching branches. From the project root in PowerShell, with the new branch checked out, run the following.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist lab feedback --language hinglish
if ($LASTEXITCODE -eq 0) {
    Start-Process .\data\local\lab\qwen-feedback-hinglish.html
}
```

The command reads `data/local/lab/qwen-hinglish.json` and creates or replaces the separate feedback page. It leaves the original HTML and JSON alone. It needs neither an active Ollama server nor a search index. Substitute `en` or `hi` in both places for other saved languages. If the JSON is missing, use [the comparison command](phase-5a.md#run-a-blind-comparison) to create a new run with the models available. Future comparisons include feedback automatically.

## Try it as a reviewer

1. Pick A, B, Equal or Neither on five examples. If you have already done this, choose **Skip the comparison and rate replies**. Skipping leaves the preference empty.
2. Under any reply, answer **Did this reply help you know what to do next?** Select Yes, Partly or No. Rate either version, both or neither. The ratings appear after the comparison so the source labels stay hidden during voting.
3. Choose an optional reason. For instance, select Partly and Missing detail for a reply that names a team without explaining how to proceed. Use **Possibly wrong or unsafe** for a concern that needs evidence review. This flag is local. No alert is sent.
4. Click the same rating again to clear it. A changed rating clears its previous reason. Review the totals at the bottom and choose **Download feedback (JSON)** to keep a copy. Refreshing or starting over clears unsaved selections.

The download holds the run timestamp, language, model, case IDs, round-trip times, preferences and structured feedback for each version. Missing responses are `null`. There is no free-text box, identifying field, conversation text, submission endpoint or automatic training. Store exports locally and keep them outside the repository. The original training report still contains the fictional texts.

## Read the results

| Observation | Interpretation | Follow-up |
| --- | --- | --- |
| Qwen was used | The client accepted a permitted wording pattern | Inspect whether it helped the reader |
| Qwen wins but both versions get Partly | A wording preference can coexist with a missing next step | Check the underlying handbook with a reviewer |
| Template and Qwen are equally helpful | The extra wait may bring little benefit | Compare elapsed time before choosing the default |
| A reply is flagged | A reviewer suspects a problem | Check the cited action and conditions before reusing it |
| Missing rating | The reviewer skipped the question | Exclude it from the rated denominator |

For each version, count Yes responses divided by all explicit Yes, Partly and No ratings. Report the denominator too. Two Yes ratings, one Partly and two skips yield 2/3 among three rated replies. Five examples and voluntary ratings cannot represent customer satisfaction or resolution rates.

The timing line sorts the five recorded `model_ms` values and shows the middle one in seconds. It measures the Ollama round trip, including any loading time. It excludes earlier retrieval and the reviewer's reading time. The two individual timings from separate runs cannot establish a five-case median.

## Next experiments

- [Phase 5B.2](phase-5b2.md) now compares immediate release with brief model reuse. Measure it in both orders on the target laptop. The report separates first and later calls and shows how much memory remained available. The initial model state is unverified.
- Investigate the Phase 4E ATM timing versus compensation mistakes and missed urgent expressions. Use fresh multilingual cases and independent reviewers, keeping discovered failures as regression cases.
- After the evidence checks, try a short model-written acknowledgement on fictional cases. Keep all actions and citations fixed. Reject unsupported promises, amounts, deadlines, requests for private details and changes in meaning. Use the template whenever validation is uncertain.
- Compare helpfulness, unsupported claims, escalation errors, latency and memory against the baseline before considering a larger trial. A user rating never approves policy or activates customer delivery.

## Verification

[Reopening](../bankassist/lab/qwen.py) checks the saved layout, language, fictional replies, training actions, citations and control cases. These checks cannot authenticate a report. [The page](../bankassist/lab/qwen_compare.html) keeps the original A/B order associated with each rating. [Offline tests](../tests/test_feedback.py) cover all three languages, missing files, altered replies and invalid inputs.

```powershell
& $py -m pytest -q tests/test_feedback.py tests/test_qwen.py
```

For a browser check, compare all five cases. Rate B on the first case and inspect the download. The rating must appear under the version shown for B, regardless of the random order. Repeat after skipping the comparison, check that preferences are empty, then clear the rating and confirm that the download button is disabled until another choice is made.
