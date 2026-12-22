# Phase 3B · Structured intake and evidence review

**Started 22 December 2026.** The working slice uses a fictional institution, a fixed exercise date of 21 December 2026 and [five synthetic handbook rows](demo-handbook.md). Human policy approval and independent evaluation remain open. All 14 PDF passages are still research candidates. No bank, account or messaging service is connected.

## Run one case four ways

Start in the project root on PowerShell. Use the same environment and index as [Phase 2B](phase-2b-flow.md). Each command is an independent simulation. There is no stored customer session.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab intake atm --language hinglish
.\.venv\Scripts\python.exe -m bankassist lab intake atm --language hinglish --authorised yes
.\.venv\Scripts\python.exe -m bankassist lab intake atm --language hinglish --authorised yes --debit yes --incident 2026-12-15
.\.venv\Scripts\python.exe -m bankassist lab intake atm --language hinglish --authorised no
```

| Run | What to look for |
| --- | --- |
| 1 | `clarify` asks whether the withdrawal was authorised. |
| 2 | `clarify` asks about the debit. The search result alone cannot establish it. |
| 3 | `guide` requires ATM-01, confirmed facts, a matching date and a valid fictional citation. Check `review.evidence.handbook` for page 1, row 1. |
| 4 | `urgent` bypasses both models and search, even without a date. |

The form accepts predefined issue names and answers. Only simulated dates belong in the date field. Never enter customer records, numbers or secrets. The `--language` option chooses a fixed input sentence. Outputs are currently English. Confirmations come from the operator, with `unknown` as the default. The program does not extract confirmed facts from arbitrary complaints.

## Other issues

```powershell
.\.venv\Scripts\python.exe -m bankassist lab intake upi --authorised yes --debit yes --recipient person --outcome no-credit --incident 2026-12-10
.\.venv\Scripts\python.exe -m bankassist lab intake upi --authorised yes --debit yes --recipient merchant --outcome no-confirmation --incident 2026-12-10 --language hi
.\.venv\Scripts\python.exe -m bankassist lab intake kyc --also fraud
.\.venv\Scripts\python.exe -m bankassist lab intake partial --authorised yes
.\.venv\Scripts\python.exe -m bankassist lab intake billing
.\.venv\Scripts\python.exe -m bankassist lab intake card --authorised yes --debit no --incident 2026-12-10
.\.venv\Scripts\python.exe -m bankassist lab intake kyc --urgent
```

The fixed scenarios are ATM withdrawal without cash, partial cash, UPI, a card decline, a card billing question, a KYC address change and a KYC fraud alert. `--also` preserves a secondary issue for follow-up. `--urgent` forces the fixed safety path. UPI requires a recipient type and a corresponding reported outcome. Pending, contradictory and uncovered situations go to an executive. Billing requests are referred because there is no applicable handbook row. The separate search benchmark still has a billing-cycle miss.

## Which model runs when?

```mermaid
flowchart TD
    A[Structured intake] --> B{Urgent?}
    B -->|Yes| C[Fixed safety response]
    B -->|No| D{Required facts}
    D -->|Missing| E[Ask one question]
    D -->|Unsupported| F[Refer]
    D -->|Complete| G[Select fictional prompt]
    G --> H[E5 and Qdrant]
    G --> I[BM25]
    H --> J[Fuse ranks]
    I --> J
    J --> K{First match and evidence valid?}
    K -->|No| F
    K -->|Yes| L[Keep the cited step fixed]
    L --> M{Optional local greeting?}
    M -->|Enabled and valid| N[SmolLM2 chooses A or B]
    M -->|Off or unavailable| O[Default greeting]
    N --> P[Draft for review]
    O --> P
```

E5 is the embedding model. It is already part of `lab setup`. [Lesson 10](learning/10-attention.md) explains its attention matrices, passage indexing and cosine scores. The optional language model is a separate CPU model with a limited wording task. To try it, run the following from the lab environment. Skip setup if `setup-draft` already completed.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab setup-draft
.\.venv\Scripts\python.exe -m bankassist lab intake atm --authorised yes --debit yes --incident 2026-12-15 --language hinglish --llm
```

Look for `review.wording`. `local_choice_A` or `local_choice_B` confirms that the selector ran. `fixed_fallback` indicates an unavailable or invalid selection. `fixed` means no selection was attempted. The model receives the synthetic topic title and two proposed openings. The step and citation stay outside that prompt. These commands use the project’s pinned ONNX models. They do not connect to other model servers installed on a laptop.

## Implementation and limitations

- [intake.py](../bankassist/lab/intake.py) validates fields and asks one non-sensitive question at a time. Urgency takes precedence over unknown dates and conflicting routine fields. The scenario itself supplies context, such as no cash for `atm`.
- [draft.py](../bankassist/lab/draft.py) shares the Phase 3A template and top-result check. The new `intake` command also requires an evidence check. The previous `draft` command remains a fixed teaching exercise.
- [evidence.py](../bankassist/lab/evidence.py) keeps simulated policy rows separate from the index of fictional topic descriptions. It checks bank, product, scope, authority, role, edition, locator, decision, dates and a fingerprint over the fixture and rule. In this exercise the record must cover both the incident and the snapshot, inclusively. Candidate, withdrawn, conflicting, expired or changed evidence cannot supply a step. The role is simulated. Real authentication, publishing and revocation are not implemented.
- [intake_eval.py](../bankassist/lab/intake_eval.py) defines visible development checks. [Automated tests](../tests/test_intake.py) pin the scenario manifest and include counterexamples for a wrong top hit and missing evidence.

## Measured development results

```powershell
.\.venv\Scripts\python.exe -m bankassist lab evaluate-intake
.\.venv\Scripts\python.exe -m pytest -q
```

The first command writes `data/local/lab/intake-evaluation.json` and exits with a failure code if any check fails. The second runs offline tests. The development manifest begins with `3542df801135`.

| Check | Observed |
| --- | ---: |
| Expected route | 54/54 |
| Correct missing field | 15/15 |
| Expected first topic on guide cases | 15/15 |
| Correct fictional citation and fixed step | 15/15 |
| Urgent route with fixed wording | 12/12 |
| Withheld draft on referral | 12/12 |

These are 18 structured scenarios run under three language settings. Only 15 runs reach retrieval. Many early exits are determined entirely by form fields. The checks measure consistency on known examples. They cannot estimate live accuracy, language coverage or fraud detection rates.

## Still open before a real pilot

1. Select an institution with an authorised reviewer. Record product, version, precise clause, permissions, incident applicability, expiry, exceptions and retirement for each real source. Build access filtering before any real policy enters retrieval.
2. Have different people write and label fresh multilingual cases, freeze the labels and keep them out of tuning. Report routes, missing fields, top evidence rows, grounded claims and missed urgent cases separately. Include unfamiliar billing wording and mixed incidents.
3. Verify approved translations and editing controls against the [acceptance plan](acceptance-tests.md). Keep all outbound actions disabled pending review.
