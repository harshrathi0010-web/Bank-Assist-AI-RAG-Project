# Phase 5C · Safer intake and evidence a reviewer can inspect

27 December 2026 · Training only · [6A implementation roadmap](phase-6a-roadmap.md)

A person says their ATM debit was reversed after the deadline and asks what is payable for the delay. A deadline is part of the story. The question concerns compensation. A search for timing can retrieve an authentic document and still lead the executive to the wrong answer.

Three parts of BankAssist now handle this problem.

1. **Screen the first message.** Reports of another person withdrawing cash, an unrecognised transaction or a disclosed credential can require urgent handling. The manual urgent control and automatic checks run before routine questions and search. The rules use bounded phrases and can still miss unfamiliar wording.
2. **Identify the question.** Phase 5C adds an optional ranking method for research. It distinguishes a wait, a remedy, an appeal and filing a dispute. In guided intake a clue can flag a conflict but cannot confirm a fact. The executive must still choose the goal.
3. **Show the evidence.** An eligible guided request returns an internal review note with the exact extracted FAQ or table row, its shared conditions and citation. The source stays in its original language. The note uses a controlled template in English, Hindi or Hinglish. Every policy result still has `draft: null`. The reviewer receives no send, copy or approval ticket for research PDFs.

## Try it on Windows

Save a separate copy of any unsaved editor work, especially `GPT.md`. Check `git status --short` in BankAssist-Study and preserve any local changes. In PowerShell, switch on a clean working tree.

```powershell
git fetch origin
git switch phase-5c-grounding
$py = ".\.venv\Scripts\python.exe"
& $py -m pytest -q tests/test_grounding.py
```

The focused tests use fictional passages. No Ollama, model weights or PDF index are needed for them. Real PDF search uses the existing [Phase 4 setup](phase-4c.md#run-on-windows). Stop the desk with Ctrl+C before opening the same local index from another process.

### Check the first response offline

```powershell
"A stranger withdrew cash at the ATM." | & $py -m bankassist policy intake
"UPI failed and my account was debited." | & $py -m bankassist policy intake
```

The first route must be `urgent` with a fixed message. The second must be `clarify` with the field `channel`. Neither should search or ask Qwen for wording.

### Inspect the ranking

```powershell
$q = "My ATM withdrawal was reversed past the deadline. Is anything payable for that delay?"
& $py -m bankassist policy search $q --method trial --explain
& $py -m bankassist policy search $q --method intent --explain
```

Look at `ranking.clues` and the first locator. The 5C method should select `compensation` and return S9 Q21 ahead of the timing FAQ Q20. This search uses a fictional query and shows research candidates. The executive intake path sends only a controlled internal query to retrieval after the facts are confirmed.

### Reproduce the evaluation

```powershell
& $py -m bankassist policy audit --intent
if ($LASTEXITCODE -eq 0) { Start-Process .\data\local\policy\intent-audit.html }
```

The page compares the default 4D search with the optional 5C method. The JSON uses `ranked` for the default and `trial` for the selected experiment. Look for `intent-5c` in `manifest.software.trial`. Run `policy audit` without the flag to reproduce the earlier 4E comparison in `audit.html`. A completed failed run still writes a diagnostic report. A startup failure can leave a previous file in place, so check the terminal and report timestamp.

For a missing or stale PDF index, rebuild with `& $py -m bankassist policy build` after closing the desk and verifying the cached PDF sources. The audit expects the full fixture set. A missing or withdrawn target should stop scoring. Keep the withdrawal in place and investigate it.

### Inspect the web desk

```powershell
& $py -m bankassist desk --open
```

Keep the terminal running. Open **Intake** and choose a fictional example.

| Example | Action | What to look for |
| --- | --- | --- |
| ATM · Unrecognised withdrawal | Start intake | Urgent message on the first turn. The complaint field clears. |
| ATM · Compensation for a delay | Confirm the fictional withdrawal was authorised, no cash emerged, the goal is compensation, a debit occurred and the case is domestic. Use 20 December 2026 as the exercise date. | S9 Q21, page 3, an internal note, the extracted text and the PDF link. Selecting timing instead triggers a conflict. |
| UPI · Missing payment type | Confirm a merchant, authorisation, no merchant confirmation, debit and domestic scope. Use the same exercise date. | S1 row 4(b), page 4. Expand **Read shared conditions** to inspect the context from page 3. |
| Checked extractions only | Repeat a case without a local extraction check | Refer if no checked passage is eligible. Checking an extraction never approves a banking rule. |

Change the last answer. The old evidence should disappear. This exercise retains the fixed training date of 21 December 2026. It cannot infer an applicable bank, effective period or customer entitlement.

## What the results mean

Two Linux CPU audits ran with socket creation blocked, using real cached multilingual E5, local Qdrant and 14 passages extracted from the same four pinned PDFs. Questions were synthetic. Rankings use the same candidate eligibility and weights. Each mode shares an E5 lookup with its baseline.

| Public set | 4D first | 4E first | 5C first | 5C within five |
| --- | ---: | ---: | ---: | ---: |
| Regression, 120 scenarios | 360/360 | 360/360 | 360/360 | 360/360 |
| Development, 16 scenarios | 39/48 | 47/48 | 47/48 | 47/48 |
| Reused stress set, 12 scenarios | 22/36 | 26/36 | 33/36 | 33/36 |

The seven gains were on the ATM probes P01 to P04. The 5C stress MRR@5 was 0.9167. The three P09 phrasings still ask for confirmation of the payment type. They count as misses in raw search. Top-five recall was **91.67%**, below the 98% engineering target. X11 in Hinglish also remains a clarification on the development set. Keep these cases in the denominator.

Guided intake matched **750/750** outcomes including 150 urgent routes and 360 evidence reviews. All 12 existing controls passed. The 360 evidence reviews compare the returned text, conditions, passage ID and fingerprint to the expected extraction. The separate first-contact set passed **48/48** including **21/21** urgent versions. In the original 12 urgent phrasings, first-turn detection improved from 8 to 12. The new cases and translations are public regression checks. Do not add these counts together or present them as independent accuracy.

The earlier ranking errors were visible while writing these rules. Independent reviewers still need to label fresh examples. These checks establish agreement with the local extraction. They cannot prove that a PDF was transcribed correctly, that its guidance is current, or that it applies to a specific customer. No source was promoted, no customer answer was generated and no pilot was authorised.

### Verification limits

The full Python 3.12 lab suite passed 396 tests in a clean checkout. Core environments on 3.12 and 3.13 each passed 388 tests with eight optional skips. The earlier desk exercise in Chromium checked the compensation and UPI merchant flows, the urgent path and clearing old evidence at widths of 1,220, 390 and 320 pixels. An automated check blocked a later combined rerun after a telemetry connection attempt. The final retrieval audits were run separately with socket creation denied. Verify network isolation on the target machine and keep all test inputs fictional.

## Trace the implementation

| Component | What runs |
| --- | --- |
| [Screening](../bankassist/policy/retrieval.py) and [incident cues](../bankassist/policy/risk.py) | Normalize the message, recognize spaced credential terms, prioritize an urgent incident and block sensitive input. |
| [Intent](../bankassist/policy/intent.py) and [ranking](../bankassist/policy/ranking.py) | Refine Phase 4E lexical clues for ATM requests. Preserve product and channel constraints, E5 input and ranking weights. |
| [Intake](../bankassist/policy/complaints.py) and [lookup](../bankassist/policy/lookup.py) | Ask for missing facts, reject conflicts, enforce extraction eligibility and match the exact allowed source and locator. Return the internal `EvidenceMatch` object. |
| [Grounding](../bankassist/policy/grounding.py) and [browser](../bankassist/desk/static/intake.js) | Validate the passage identity, topic, channel, revision, pages and shared conditions. Build the citation and internal response from the same passage. Render all extracted strings as text. |
| [First-contact checks](../bankassist/policy/first_turn.py), [fixtures](../evaluation/phase5c/first_turn.psv) and [tests](../tests/test_grounding.py) | Verify routing, no lookup on a stop, full evidence correspondence, rejected malformed results and API separation. The private reviewer workflow excludes the new public first-turn wording. |

Next, implement [Phase 6A](phase-6a-roadmap.md) beginning with the response contracts. Preserve the original desk while integrating the backend.
