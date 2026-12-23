# Lesson 11 · Follow a UPI complaint through Python

**Goal** · Explain why the same first sentence can produce a question, urgent handling, a referral or two different citations. You will use Python classes, validation, dictionaries, regular expressions, dependency injection and similarity search.

[Run the desk](../phase-4b.md) · [Read the decision code](../../bankassist/policy/complaints.py) · [Review the original benchmark](../phase-4.md)

## 1. Predict the next step

> UPI se paise kat gaye.

We know the speaker mentioned UPI. The phrase suggests a debit. We still need to verify the transaction type, authorisation and what happened at the other end. Searching immediately could put the merchant row above a transfer to a friend.

Choose **Intake → UPI · Missing payment type → Start intake**. The first question should ask whether the payment went to a person or a shop. Select a person. Try **No** on the authorisation question. Start again and select **Yes** instead. Notice how one answer changes the rest of the procedure.

## 2. Trace one turn

From PowerShell at the project root, start Python.

```powershell
.\.venv\Scripts\python.exe
```

Paste these lines into Python.

```python
from bankassist.policy.complaints import Complaint, assess
message = Complaint(text="UPI se paise kat gaye", language="hinglish")
result = assess(message)
print(result["signals"])
print(result["confirmed"])
print(result["route"])
print(result["question"]["field"])
print(result["question"]["text"])
```

| Expression | What happens |
| --- | --- |
| `from ... import` | Load the request class and the function that routes one turn. |
| `Complaint(...)` | Pydantic builds a typed request. The question language is Hinglish. The facts start empty. |
| `assess(message)` | Create an `IntakeTurn` object and run its `route()` method. |
| `result["signals"]` | The dictionary contains a UPI product clue and a possible debit. |
| `result["confirmed"]` | An empty dictionary means the executive has confirmed nothing. |
| `result["route"]` | `clarify` means a missing answer can change the next action. |
| `result["question"]["field"]` | `channel` identifies which controlled field to fill. |
| `result["question"]["text"]` | Look up the question in the chosen language. |

**What is a class doing here?** `Complaint` describes allowed data. `Facts` limits answer values. `IntakeTurn` groups the logic and intermediate state for one request. Inside an instance method, `self` refers to that one object. Every answer creates a new turn and reevaluates the original complaint.

## 3. Change one answer

```python
facts = {"channel": "upi-person"}
next_turn = Complaint(text=message.text, language="hinglish", facts=facts)
print(assess(next_turn)["question"]["field"])
facts["authorised"] = "no"
urgent = assess(Complaint(text=message.text, facts=facts))
print(urgent["route"], urgent["citation"])
```

The first output is `authorised`. The second is `urgent None`. The early return in `route()` prevents an ordinary payment search. The application has no permission to confirm the transaction itself.

## 4. Make the search boundary visible

Run the next example even if you have no models installed. We pass a function into another function. This is called **dependency injection**.

```python
calls = []
def pretend_search(intent, *, checked_only):
    calls.append(intent)
    return None

facts = dict(channel="upi-person", authorised="yes", outcome="no-credit",
             debit="yes", domestic="yes", incident="2026-12-15")
ready = Complaint(text=message.text, facts=facts)
answer = assess(ready, lookup=pretend_search)
print(calls)
print(answer["route"], answer["reason"])
```

Expect `['upi-person']` followed by `refer evidence_unavailable`. The search function received an intent. It never saw your raw complaint. The star in the parameter list requires `checked_only` to be passed by name. Returning `None` simulates missing evidence without disabling the database.

## 5. Run the actual retrieval

With the [PDF index installed](../phase-4.md#run-the-first-implementation), omit the replacement function.

```python
answer = assess(ready)
print(answer["route"], answer["reason"])
print((answer["citation"] or {}).get("locator"))
print(answer["draft"])
```

For the tested snapshot, the locator is `4(a)`. The draft is always `None`. The candidate gives an executive a location to inspect.

[lookup.py](../../bankassist/policy/lookup.py) maps the intent to a fixed phrase. BM25 looks for matching words. E5 encodes the phrase into 384 coordinates and Qdrant finds nearby passages. Reciprocal rank fusion combines the orders. Python checks the requested topic, source and row. An expected row missing from the returned list cannot be invented. When filtering leaves one candidate, getting it first is weak evidence about ranking quality.

## 6. Read the code in execution order

| File | Function or class | What to notice |
| --- | --- | --- |
| [intake.js](../../bankassist/desk/static/intake.js) | `advance` | The current answers become a dictionary. The browser ignores results for a superseded turn. |
| [Desk API](../../bankassist/desk/__init__.py) | `intake` | The endpoint checks the Executive role before work and checks the session again afterwards. |
| [complaints.py](../../bankassist/policy/complaints.py) | `Complaint`, `Facts`, `IntakeTurn.route` | Validation and early exits come first. |
| [retrieval.py](../../bankassist/policy/retrieval.py) | `normalize`, `screen`, `scope` | Unicode normalisation, regular expressions and product clues operate locally. |
| [questions.py](../../bankassist/policy/questions.py) | `question` | The same machine-readable value can have three different language labels. |
| [complaints.py](../../bankassist/policy/complaints.py) | `review_facts`, `conflict`, `payment`, `find` | Follow each guard until the first missing fact, exception or retrieval request. |
| [lookup.py](../../bankassist/policy/lookup.py) | `research_session` | A context manager closes resources and releases the lock even after an error. |
| [dialogues.py](../../bankassist/policy/dialogues.py) | `exercise` | The test supplies only the fact that was requested, then checks the destination. |

## 7. Practice

1. Change `channel` to `upi-merchant` but leave `outcome` as `no-credit`. Predict the reason before running Python.
2. Now use `no-confirmation`. Which row should appear?
3. Set the date to `2026-02-29`. Does the system call search?
4. Why can 42 successful guided conversations coexist with 37 correct first hits in the retrieval benchmark?

<details>
<summary>Check your answers</summary>

1. The field combination is inconsistent. Expect `refer` and `conflicting_facts`.
2. For the verified development snapshot, expect S1 4(b).
3. That date does not exist. Expect a new incident-date question and no search.
4. The first test supplies correct answers and checks a compatible locator. The second ranks the original queries across all passages without those facts. They measure different tasks.

</details>

Exit the Python shell with `exit()`. To run the automated exercise from PowerShell use `.\.venv\Scripts\python.exe -m bankassist policy evaluate-intake`.
