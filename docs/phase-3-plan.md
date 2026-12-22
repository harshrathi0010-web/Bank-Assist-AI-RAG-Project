# Phase 3 · From ranked passages to review drafts

**21 December 2026 · Phase 3A runs locally on ten fixed fictional cases.** The next milestones require additional review. The current application has no connection to customer records, delivery channels or live banking systems.

## The problem this phase solves

“ATM se paise nahi nikle” tells us the person received no cash. Our [search experiment](phase-2b-flow.md) ranks a passage about a failed withdrawal with an account debit first. That passage supplies a possible topic. Only a separate confirmation can establish the debit.

Try the two scenarios in order. The search sentence is identical. The second case adds a simulated confirmation of a debit. Both examples assume the withdrawal was authorised.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab draft atm
.\.venv\Scripts\python.exe -m bankassist lab draft atm-debited
```

The first asks “Does your account show a debit for this ATM withdrawal?” The second searches the lab and can draft a request for ATM support to review that issue. No refund date, transaction status or completed action is inferred.

## 3A · Implemented flow

```mermaid
flowchart TD
    A[Choose a fictional case] --> B{Urgent signal or override?}
    B -->|Yes| C[Fixed safety message]
    B -->|No| D{Case facts}
    D -->|Missing detail| E[Ask one question]
    D -->|Outside scope| F[Refer to a specialist]
    D -->|Ready| G[Run hybrid search]
    G --> H{Current demo rule and exact facts match?}
    H -->|No| F
    H -->|Yes| I[Keep the step fixed]
    I --> J{Optional local model?}
    J -->|Available| K[Choose opening A or B]
    J -->|Off or unavailable| L[Use default opening]
    K --> M[Show draft and separate evidence]
    L --> M
    C --> N[Human review]
    E --> N
    F --> N
    M --> N
```

### Follow the execution order

1. [The lab CLI](../bankassist/lab/__init__.py) accepts only case names for `draft`. Switches include `--urgent` and `--llm`. [The case file](../bankassist/lab/draft.py) pairs each fictional question with separately recorded facts. It does not parse arbitrary complaints.
2. `review_case()` handles manual urgency, the [existing stop checks](../bankassist/lab/ranking.py), out-of-scope issues and the missing debit before loading the search models. The fixed urgent message references the [RBI public awareness leaflet, page 1](https://rbi.org.in/financialeducation/FLW2026/English/69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf#page=1). The bank-specific handoff process still needs approval.
3. For routine cases, `_retrieve()` calls `_experiment()`. It verifies the local Qdrant collection, uses E5 for dense retrieval and BM25 for keyword retrieval, then combines the two orderings. The search receives the sentence only. Confirmed facts are withheld from ranking.
4. `review_case()` checks the first hybrid ID against the synthetic source, fixture edition and matching demo rule. The confirmed fact set must equal the conditions of that rule. An unknown source, missing rule, absent result or mismatch produces a referral with no draft. An unavailable local index also produces a referral. The program never silently selects a lower-ranked rule.
5. The matching `Rule.step` stays fixed. An optional local language model can choose between two greetings. It sees only a fictional topic title and the two alternatives. All other routes skip this step. `draft` contains only proposed wording. `review` contains the team, reason, facts, evidence and wording mode for the executive.
6. Every result is marked `synthetic_only` and `human_review_required`. There is no approval button, automatic send or account action. The demo references use `urn:bankassist:synthetic:…` identifiers. The fixture describes the topic. The fictional `demo-v1` playbook supplies the next step. These references do not grant approval to any bank policy.

### Run on Windows

Use PowerShell in a checkout containing this phase. If `lab evaluate` is already working, skip the installation block. For a new environment, review the [Windows prerequisites](phase-2b-flow.md) first.

```powershell
py scripts\setup.py
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lab.txt
.\.venv\Scripts\python.exe -m bankassist lab setup
```

```powershell
.\.venv\Scripts\python.exe -m bankassist lab draft --help
.\.venv\Scripts\python.exe -m bankassist lab draft upi
.\.venv\Scripts\python.exe -m bankassist lab draft upi-shop
.\.venv\Scripts\python.exe -m bankassist lab draft billing
.\.venv\Scripts\python.exe -m bankassist lab draft fraud
.\.venv\Scripts\python.exe -m bankassist lab draft kyc --urgent
```

### Optional language model

```powershell
.\.venv\Scripts\python.exe -m bankassist lab setup-draft
.\.venv\Scripts\python.exe -m bankassist lab draft atm-debited --llm
```

`setup-draft` verifies or fetches about 139 MB of [SmolLM2 135M Instruct assets](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/tree/12fd25f77366fa6b3b4b768ec3050bf629380bac). It is separate from the E5 lab setup. No cloud API key is required. [wording.py](../bankassist/lab/wording.py) runs a single CPU inference and compares the two next-token scores for A and B. The reply always uses a predefined opening. If the optional model fails, `review.wording` becomes `fixed_fallback`. The default template works without downloading this model.

### Local run and checks

The following outcomes were observed with the Phase 2B index and the optional local model. These are scripted demonstrations, not independent accuracy estimates.

| Scenario | Route | Observation |
| --- | --- | --- |
| `atm` | Clarify | Ask whether there was a debit. |
| `atm-debited` | Guide | ATM-01 and the matching demo step. |
| `upi` | Clarify | Distinguish a person from a merchant. |
| `upi-person` | Guide | UPI-01 for a transfer without recipient credit. |
| `upi-shop` | Guide | UPI-02 for missing merchant confirmation. |
| `card` | Guide | CARD-02 for a declined purchase with no debit reported. |
| `kyc` | Guide | KYC-01 for an address change. |
| `fraud` | Urgent | Fixed response before search or wording. |
| `partial` | Refer | A partial cash dispense falls outside this playbook. |
| `billing` | Refer | The first hit was CARD-02. A billing question fails the decline rule. |

Run `.\.venv\Scripts\python.exe -m pytest -q` to check the [routing rules](../tests/test_draft.py), [embedding math](../tests/test_lab_runtime.py) and existing suite without model downloads. Run `lab evaluate` separately to measure retrieval. Both a correct topic and a correct next step matter.

## 3B · Evidence review and independent evaluation

**Update on 22 December 2026.** [Structured intake, synthetic evidence checks and development results](phase-3b.md) are now available. The following items describe the full milestone. Real policy approvals and independent evaluation remain open.

1. Choose a reference institution and designate the policy reviewer. Require bank, product, scope, authority, precise page and row, effective dates, version and access permissions. Test expiry, withdrawal and conflicts. Keep every existing PDF candidate out of drafting until reviewed.
2. Collect previously unseen multilingual examples including mixed fraud and KYC incidents, ambiguous debits and card billing. Use different people to author and label cases. Freeze the evaluation set before adjusting retrieval. Measure route, missing fact, top row and supported claims separately.
3. Build a structured fact intake for an executive, with an explicit unknown state and manual urgent override. Preserve non-urgent issues for follow-up. Verify urgent handling with search, network and wording disabled.

## 3C · Review interface and release decision

**Update on 22 December 2026.** The [local training desk](phase-3c.md) implements the synthetic workflow and a release decision. The pilot remains on hold pending independent evidence, identity and language checks.

Add a side-by-side draft and evidence view, role-based access, edit invalidation, revalidation, reviewer decisions and minimal audit records. Test approved English, Hindi and Hinglish wording. Check the [BRD](BRD.md) and [acceptance scenarios](acceptance-tests.md) before any pilot. An incorrect critical instruction, missed urgent case or sensitive disclosure blocks release. Hosting, live integrations and outbound replies remain separate decisions.
