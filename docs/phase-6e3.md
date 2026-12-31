# Phase 6E.3 · Draft a follow-up from approved evidence

**31 December 2026 · Staff training only**

When a customer reports a debit, the PDF can identify the matching failure scenario. It cannot tell us what happened to this particular payment afterwards. The draft acknowledges the report and asks one question about the current outcome. Staff can compare the wording with two highlighted excerpts and read the full conditions before deciding what to do next.

## Try it on Windows

Save any edited files and preserve local work before switching branches. Stop the previous accounts server with Ctrl+C. Open PowerShell in your project directory and run

```powershell
git status --short
git fetch origin
git switch phase-6e3-grounded-drafts
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist accounts --open
```

Leave that terminal running. This first run uses Lite search and a fixed template. No extra packages or database reset are required on a 6E.2 setup. You need the verified local PDF collection, an executive and an admin. Use fictional data only.

1. Follow the [6E.2 walkthrough](phase-6e2.md) to get a confirmed ATM complaint for Training bank A dated 20 December 2026. The executive proposes `S1:1(a)` and an independent admin approves a window covering that date, with a current UTC review deadline. You can reuse an eligible ticket already in review.
2. As the assigned executive, open **My queue**, open that complaint and select **Start review** if needed. Choose **Preview PDF evidence** and verify the bank, incident date, reference and approval.
3. Choose **Prepare review draft**. Look for **Template · Qwen off**, the ticket language, one follow-up question and two highlighted matches. Compare [1] with the row on page 4 and [2] with the shared conditions on page 3. Read both sections. A matching phrase alone does not establish eligibility for a remedy.
4. Close the dialog. Refresh **My Complaints** as the customer. Preparing the draft should have left the timeline unchanged. The existing customer guide and the executive's **AI suggestion** are separate features.

For a second run, stop the Lite server. If your [E5 installation](phase-6c.md) and local Ollama model are ready, start Ollama and run

```powershell
ollama list
& $py -m bankassist accounts --chat-search e5 --qwen --open
```

Look for `qwen2.5:3b` in the model list. Repeat the same preview on the same ticket. **Qwen selected the wording** confirms an accepted model reply. A template label tells you the model was off, busy, unavailable or its wording was rejected. The two paths can produce identical words. On an 8 GB laptop you can omit `--chat-search e5` and keep `--qwen` to try Lite with Qwen. Run one server at a time.

## What to look for

| Confirmed issue | Required evidence | Question to check |
| --- | --- | --- |
| ATM debit without cash | S1 row 1(a) | Has the debit been reversed? |
| UPI transfer without recipient credit | S1 row 4(a) | Has the recipient received the money since? |
| UPI payment without merchant confirmation | S1 row 4(b) | Has the merchant received confirmation since? |

A Hinglish ATM draft might read “Is pareshani ke liye humein afsos hai. Aapne bataya ki account se paise kat gaye, lekin ATM se cash nahi mila. Kya paise account mein wapas aa gaye hain ya abhi bhi debit dikh raha hai?”

The report describes the customer's account of the incident. The question checks what is still unknown. No draft announces a transaction result, refund, amount or deadline. The app cannot look up an actual payment or file a complaint with a bank.

## Follow the Python execution

1. [The portal](../bankassist/platform/static/sources.js) submits the displayed ticket `version`, approval sequence `seq` and passage `revision` to `POST /v1/complaints/{ref}/evidence/draft`. These three values identify the view the reviewer saw. The endpoint rejects prompts, free text and client-supplied source or language overrides.
2. [The review route](../bankassist/platform/evidence_preview.py) authenticates staff, reads the assigned ticket and repeats [6E.2 eligibility and ranking](phase-6e2.md). A matching sequence matters even if the PDF bytes stayed the same after a new approval. The expected row must be found by both searches and rank first after fusion.
3. [The context builder](../bankassist/platform/evidence_draft.py) requires a supported page pair, the precise row opening, a reversal reference and the domestic scope phrase. It refuses combined passage and condition text over 4,096 characters instead of cutting off qualifiers. The complete approved passage stays available for human review.
4. **Constrained generation** sends only the two allowlisted public spans, language, fixed report and two permitted wording patterns to [local Ollama](../bankassist/lab/ollama.py) when enabled. Each pattern pairs an opening with a follow-up question. Python checks exact membership and inserts the fixed report into `[STEP]`. Raw completion text, the rest of the PDF and instructions in it cannot become the draft. Ticket identifiers, account details, dates, names and chat history stay out of the model request.
5. [The accounts app](../bankassist/platform/__init__.py) shares one non-blocking model lock across chat, ordinary suggestions and these drafts. No database transaction spans inference. If the model fails, a fixed template is available only for eligible evidence. If evidence or access fails, no draft is returned. Approval, ticket access, document revision and eligibility are checked again after inference.
6. The staff response has `customer_ready=false` and no send token. No draft is saved to the ticket or proposal store. The dialog clears on close, leaving the tab or after one minute of display. Closing it during generation stops the browser waiting. The local model may finish an in-flight call. An already displayed snapshot has no live revocation feed.

## Test the boundaries

```powershell
& $py -m pytest -q tests/test_evidence_draft.py tests/test_evidence_preview.py tests/test_accounts.py
& $py -m bankassist quality --strict
```

The first command tests the draft, preview and registered account workflows with isolated fixtures. The strict quality run covers the earlier 300 fictional chat prompts. Neither command needs a live model.

For a manual stale-version check use a disposable training approval. Leave the preview open on one device or window, retire its approval in a separate admin session, then try to prepare a draft. Expect **Evidence withheld**. If your browser hid the preview tab, reopen it and check again. Reapproval requires a new review. A missing bank selection, unconfirmed facts, urgent case or unsupported source cannot produce a draft.

### What was checked during development

- Local Chromium exercised the three roles with the verified PDFs, Lite and E5, including an ATM draft, the mobile layout, retirement, and customer isolation.
- A separate local check used the three supported rows from 14 verified passages, three languages, two search modes and both template and simulated selection paths. All 36 combinations produced the expected citations. These checks cover known examples. Independent accuracy remains unmeasured.
- Automated tests simulate successful, invalid and interrupted model responses. The browser exercised the unavailable-model fallback. Live Qwen latency and language quality on the target laptop still need review. No customer release or deployment is included.
