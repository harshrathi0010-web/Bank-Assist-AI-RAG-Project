# Phase 6C · From a customer question to a tracked complaint

**Local training build · 28 December 2026**

A customer can describe a problem in their own words, check the facts BankAssist understood and see the source of a suggested next step. They can stop with an answer, leave feedback or explicitly open a complaint. Only the last action creates a ticket.

Use invented cases. The training date is **21 December 2026**. This application has no access to bank accounts or payment networks. It cannot report a fraud incident to a bank, move funds, check a live balance, promise reimbursement or provide policy deadlines.

## Start from your existing Phase 6B workspace

Stop the old server with Ctrl+C. In the VS Code PowerShell terminal, check for unsaved files and local changes before switching. Keep your edits if you have any.

```powershell
git status --short
git fetch origin
git switch phase-6c-chat
$py = ".\.venv\Scripts\python.exe"
& $py -m bankassist accounts --open
```

On a fresh checkout, create the environment with `py -3.12 scripts\setup.py` first. For an empty account database only, replace the last command with `& $py -m bankassist accounts --init-admin localadmin --open`. Follow the [registration guide](phase-6b-accounts.md) to create the first admin or invite an executive. Existing Phase 6B accounts and tickets use the same database. The feedback table is created on startup. The older demo and research desk have separate commands.

Open [BankAssist](http://127.0.0.1:8030/) and **sign in as a customer** or create a customer account. Keep the terminal running. The first page is **Support chat**. Admins and executives see their own workspaces.

## Try the ATM example

1. Choose **Hinglish** before sending the first message. Type “ATM se paise nahi nikle lekin account se paise kat gaye”.
2. BankAssist already has the product, the reported debit and the missing cash. It asks for the incident date. Type “Kal hua tha”. The exercise calendar interprets yesterday as 20 December 2026.
3. For this fictional case, confirm you authorised the withdrawal and it was in India. Review the facts. Choose **Details badlein** to start over or **Haan, guidance dikhayein** to search.
4. Expand **ATM-01**. Check the quoted customer guide, revision, retrieval method and wording method. If the answer helped, choose **Yes, resolved**. Check **My Complaints**. No new ticket should appear.
5. Try again and choose **I need more help**. This records feedback only. You can also go straight to **Raise complaint** without rating the answer. In the preview, check the facts and try **Cancel**. Nothing has been filed.
6. Choose **Raise complaint → Submit complaint**. Keep the `BA-` reference. Sign out and return to **My Complaints**. The ticket should still be there. An available executive can review it. If none is available the admin can assign it later.

A customer can also use **Raise complaint** in the navigation without going through chat. **Urgent help** is available separately. A training case does not contact a real bank.

## What the chat can answer

| Fictional case | What must match | Source |
| --- | --- | --- |
| ATM withdrawal | No cash, account debited | ATM-01 |
| UPI to a person | Debited, recipient has no credit | UPI-01 |
| UPI to a merchant | Debited, confirmation missing | UPI-02 |
| Card purchase | Declined, no debit | CARD-02 |
| Individual KYC | Change residential address | KYC-01 |

Payment guidance also requires a confirmed domestic transaction, authorisation and a training date from 1 January through 21 December 2026. The customer must confirm the summary. English, Hindi and Hinglish support covers the conversation, guide steps and choices. Navigation and document titles are in English.

Other cases, including partial cash, a pending UPI payment and a duplicate card charge, can be referred for human review. Examples of separate routes include the following.

- “UPI” should prompt a question about a person or merchant.
- “I did not authorise this payment” should interrupt normal intake and display urgent training guidance. The system clears the ordinary case facts. It skips ranking and model wording.
- “My OTP is 123456” is a fictional privacy test. It should prompt the user to remove private information and keep the previous question.
- “What is my balance?” should offer review without inventing an account value.

These checks use rules. They can miss unfamiliar phrasing. The privacy filter is a precaution and cannot guarantee detection of all private data. Never enter actual account data.

## Choose a retrieval mode

Start with `lite` on an 8 GB CPU laptop. It needs no model download. Stop the accounts process before changing modes or running a separate process against the same local Qdrant directory.

| `--chat-search` | How it ranks candidates |
| --- | --- |
| `lite` (default) | BM25 plus character trigram TF-IDF |
| `e5` | BM25 plus the local multilingual E5 vector index in Qdrant |
| `rerank` | The E5 hybrid shortlist reordered by the local cross-encoder |

If you already ran [lab setup](phase-2b-flow.md), reuse your local dependencies, model files and index. Otherwise set them up once before using E5.

```powershell
& $py -m pip install --only-binary=:all: -r requirements-lab.txt
& $py -m bankassist lab setup
```

For the optional E5 and Qwen combination, first check that Ollama has `qwen2.5:3b`. Run one server at a time.

```powershell
ollama list
& $py -m bankassist accounts --chat-search e5 --qwen --open
```

`--qwen` also works with `lite`. It asks local Ollama to select a permitted opening, then the application inserts the exact retrieved step. It never asks Qwen to decide whether money was debited, select a policy, approve a refund or submit a complaint. A busy, invalid or unavailable wording service leads to the fixed answer. An unavailable search index leads to review. Neither request path downloads anything.

## Evaluate and troubleshoot

In PowerShell, use the first two commands for the default setup. The final two need the optional lab installation. Stop the E5 server first.

```powershell
& $py -m pytest -q tests/test_conversation.py tests/test_accounts.py
& $py -m bankassist.conversation.evaluate
& $py -m bankassist.conversation.evaluate --search e5
& $py -m bankassist.conversation.evaluate --search rerank
```

Each run checks five cases in three languages against their expected source and verbatim guide step. It also checks four control routes in three language settings. The observed result was **27/27 in each mode** on the same small fictional set. The 15 guided cases reduce to five fixed queries. These are regression checks, not an independent estimate of real complaint accuracy. The evaluator uses active test records and fixed wording. It never opens customer accounts or calls Ollama. The test suite separately exercises Ollama's request and response boundary with simulated responses.

If a supported case refers unexpectedly, check the facts, then **Admin → Documents** and the local retrieval mode. A withdrawn or revised article is hidden on the next chat read. Restoring an article requires a fresh answer. A source already seen on an open page cannot be recalled. Use **New chat** to start over.

## Data and release boundaries

- See the [code walkthrough](learning/15-customer-chat.md) for the request sequence and file map.
- One process keeps one chat per authenticated session in memory. A chat becomes unavailable after 20 minutes without a successful turn or action. Only the last 24 structured turns are retained. Starting over, signing out or restarting the server removes access. Reading the chat does not extend the timeout.
- The server processes raw input transiently. It stores coded facts, choices and replies in the session. The browser shows accepted user text from page memory and drops it on reload. Feedback stores a fresh random identifier and a yes/no value. Admins see counts. A complaint stores structured details and a separate timeline.
- The five customer steps are fictional. The executive handbook, candidate PDFs and real customer records are excluded from customer answer text. Admin withdrawal controls both the training suggestion and matching customer guide.
- Before any real pilot, require source-owner approval, independent safety and language evaluation, accessibility and load tests, managed identity, secure transport, data retention review and a deployment design for shared durable state. This branch runs on loopback only.
