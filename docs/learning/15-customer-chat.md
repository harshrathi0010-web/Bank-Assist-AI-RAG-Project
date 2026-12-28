# Lesson 15 · Trace one customer message

Start with the [Phase 6C walkthrough](../phase-6c.md). For this lesson, put a VS Code breakpoint in `send` in [routes.py](../../bankassist/conversation/routes.py). Send a fictional ATM message and step through the functions below. Do not log raw messages.

## 1. A message becomes a question

1. [app.js](../../bankassist/platform/static/app.js) opens the registered customer's workspace. [chat.js](../../bankassist/platform/static/chat.js) starts or reopens a conversation. The browser keeps an opaque chat ID in session storage. Its in-memory map supplies the visible user bubbles.
2. [schemas.py](../../bankassist/conversation/schemas.py) validates the shape of the request. A turn has a session ID, a version and either `text` or `choice`. The server rejects extra fields. Customers cannot set their own ticket owner or supply evidence.
3. [routes.py](../../bankassist/conversation/routes.py) checks the login, role, session, expiry, revision and currently available choices. It copies the dialogue and releases the lock before doing expensive work.
4. [guardrails.py](../../bankassist/conversation/guardrails.py) normalizes the message and checks for urgent or sensitive content first. A suspected compromise can interrupt clarification. Blocked text never advances the version.
5. [intent.py](../../bankassist/conversation/intent.py) recognizes the product and possible facts. For “ATM se paise nahi nikle lekin paise kat gaye”, look at `dialogue.facts` after extraction.

```python
{"product": "atm", "debit": "yes", "cash": "none"}
```

6. [dialogue.py](../../bankassist/conversation/dialogue.py) keeps that dictionary across turns. The next missing field is `incident`. “Kal hua tha” adds `2026-12-20` in the training calendar. The next two yes answers refer to authorisation and a domestic transaction. The final yes confirms the entire summary. Saying no to authorisation goes straight to urgent help. Saying no to the summary lets the customer correct the facts.

## 2. A confirmed case becomes a cited answer

[query_builder.py](../../bankassist/conversation/query_builder.py) rechecks the exact set of fields. Only a matching, confirmed scenario gets a query. The ATM query is `ATM withdrawal account debited but cash machine dispensed no money`. A date or customer sentence never goes into the embedding model.

[retrieval.py](../../bankassist/conversation/retrieval.py) looks for relevant descriptions within the requested product in the fictional topic index. It combines rank positions using weighted reciprocal rank fusion. If a result ranks second in BM25 and first in the vector list, its score is

$$
\frac{1}{60+2} + \frac{1.2}{60+1} \approx 0.03580.
$$

The number orders candidates. It is not a probability. A missing list or a winner absent from either list stops the answer. In `rerank` mode a cross-encoder scores each shortlisted query and description together before the final check.

[pipeline.py](../../bankassist/conversation/pipeline.py) coordinates the remaining steps.

- [context_builder.py](../../bankassist/conversation/context_builder.py) requires the top ID, product, issue and active document record to agree. Only the corresponding fictional customer step can be quoted. A wrong first hit leads to a referral even if the correct one is second.
- [prompts.py](../../bankassist/conversation/prompts.py) defines openings containing a fixed `[STEP]` marker. [generator.py](../../bankassist/conversation/generator.py) can ask the local wording model to choose one. The step itself comes from code. The model lock is shared with the executive workspace so two requests cannot run the model simultaneously.
- [validator.py](../../bankassist/conversation/validator.py) checks the revision, language-specific step and entire rendered answer. The API rechecks the session, conversation version and source after inference. A late answer cannot replace an urgent turn that has already been accepted.

## 3. An answer becomes a complaint only with consent

| Request | Effect |
| --- | --- |
| `POST /v1/chat/sessions` | Begin a chat in the chosen language. This replaces the previous chat for this login. |
| `GET /v1/chat/{session_id}` | Return structured history, redacting expired sources. |
| `POST /v1/chat/messages` | Process one typed message or offered choice. |
| `POST /v1/chat/feedback` | Record a helpfulness vote for a current guided answer. No ticket is created. |
| `POST /v1/chat/escalate` | Require `confirm: true` and an eligible chat. Return the same reference on retry. |

[escalation.py](../../bankassist/conversation/escalation.py) creates the preview using a limited set of fields. [store.py](../../bankassist/platform/store.py) enforces ownership and a unique submission key. If two requests arrive together, per-chat serialization and the database constraint protect against duplicate tickets. Starting a separate chat creates a new submission key.

Try two tabs with different fictional customers. Submit a complaint in one. The other should have no access to the chat or ticket. Then withdraw ATM-01 from the admin workspace and reopen the first conversation. Its old citation should disappear on refresh.

## 4. Check the result

[evaluate.py](../../bankassist/conversation/evaluate.py) replays 27 fixed checks with no live model calls for wording. [test_conversation.py](../../tests/test_conversation.py) covers extraction, ranking and constrained wording. [test_accounts.py](../../tests/test_accounts.py) tests the real HTTP paths, including a deliberately delayed model, competing submissions, sign-out and source withdrawal. Run the [test commands](../phase-6c.md#evaluate-and-troubleshoot) whenever a supported case or source changes.
