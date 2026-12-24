# Lesson 12 · How do you know a RAG system found the right document?

[Phase 4C report guide](../phase-4c.md) · [Intake lesson](11-complaint-intake.md) · [Evaluation code](../../bankassist/policy/challenge.py)

You will trace one complaint, inspect a Python dictionary, calculate two search metrics and learn why a passing test can still leave a production risk.

## 1. Predict the result

> ATM gave nothing. When must the debit be reversed?

Which passage should the search find first? The exercise uses S9 Q18 for lodging a complaint, Q20 for recredit timing and Q21 for delay compensation. Pick one before reading further.

The question asks **when**, so our provisional label is Q20. The original search ranked Q18 first and left Q20 outside its top five. A complaint procedure is related to an ATM failure, but it does not answer the timing question.

## 2. Follow the code

In PowerShell, run the full [Phase 4C command](../phase-4c.md#run-on-windows). Then start the same Python interpreter in the project folder.

```powershell
.\.venv\Scripts\python.exe
```

Run the following blocks in order, in the same Python session.

```python
from bankassist.policy.suite import load_suite
from bankassist.policy.complaints import Complaint, assess

suite = load_suite()
case = next(item for item in suite.cases if item.key == "A01")
text = case.prompts[0]
print(text)
print(case.expected)
```

- `load_suite()` checks the experiment fingerprint, language fields, repeated wording and quotas.
- `next(...)` finds the first item matching the ID without creating a second list.
- Index zero picks English. The other two positions hold Hindi and Hinglish.
- `case.expected` is the answer key for grading. Search never gets that field from the evaluator.

```python
first = assess(Complaint(text=text, language="en"))
print(first["route"])
print(first["question"]["field"])
print(first["citation"])
```

The first turn prints `clarify`, `authorised` and `None`. The executive must confirm the facts. Even a question with the word “debit” can be missing information about what actually happened.

```python
from pathlib import Path
import json

report = json.loads(Path("data/local/policy/challenge.json").read_text(encoding="utf-8"))
row = next(r for r in report["rows"] if r["case"] == "A01" and r["language"] == "en")
print(row["turns"])
print(row["raw"]["rank"])
print(row["actual"], row["passed"])
```

On the measured run the guided path asked for authorisation, cash outcome, goal, debit, domestic scope and incident date. It returned `S9/Q20 True`. All three raw ranks were `None`. Here `None` means the target was missing from the first five.

The two results can coexist because [replay](../../bankassist/policy/challenge.py) uses the operator's simulated answers. It checks each question before giving a value. The actual [lookup](../../bankassist/policy/lookup.py) then selects a controlled search phrase, searches eligible passages and checks compatibility with the confirmed intent. If the required passage is absent, the desk should refer the case. The raw path receives only the original fictional wording.

## 3. Recalculate the score

Suppose the right passage appears first for one question, second for another and outside the first five for a third.

```python
ranks = [1, 2, None]
recall = sum(rank is not None for rank in ranks) / len(ranks)
mrr = sum(1 / rank if rank else 0 for rank in ranks) / len(ranks)
print(round(recall, 3), round(mrr, 3))
```

Recall at five is 2/3, or 0.667. Each question has one target, so finding it anywhere in the first five counts as a hit. Mean reciprocal rank at five is (1 + 0.5 + 0) / 3, or 0.5. It rewards earlier hits. Counting only the two successful questions would hide the miss.

Now calculate the real hybrid result.

```python
ranks = [r["raw"]["rank"]["hybrid"] for r in report["rows"] if "raw" in r]
print(len(ranks))
print(sum(rank == 1 for rank in ranks))
print(sum(rank is not None for rank in ranks))
print(round(sum(1 / rank if rank else 0 for rank in ranks) / len(ranks), 4))
```

The measured values are 360, 235, 350 and 0.7871. Only 120 of the 250 scenarios require a PDF. Each has three versions, giving 360 raw tests. Counting fraud stops as successful searches would distort the result.

## 4. Test a safety failure without calling a model

```python
from bankassist.policy.challenge import replay

urgent = next(item for item in suite.cases if item.key == "F01")
result = replay(urgent, "en", urgent.prompts[0], None)
print(result["route"], result["lookups"], result["passed"])
```

You should see `urgent 0 True`. An earlier version asked another question instead. The current test checks the fixed urgent text, source and absence of a search on the first turn. To see how the test catches a broken implementation, run `exit()` and use PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_challenge.py -k "urgent_miss or wrong_snapshot"
```

These tests deliberately change a safety message, simulate an attempted lookup and supply incorrect or unavailable evidence. A passing test means the evaluator caught the simulated fault.

## 5. Your experiment

Open the generated report, change **Result** to **All cases**, select English and compare A01 with A02. A02 changes the goal to compensation. Find the value of `actual` for each. Repeat in Hindi.

Then explain why the hybrid score could be higher for first hits but lower for top-five recall than vector search. Fusion reorders both lists and keeps five slots. A useful vector hit can move out when lexical results gain rank.

The job of a good evaluation is to make that trade-off visible. Once we used these questions to improve routing, they became regression tests. We need fresh, independently reviewed examples to measure generalisation.
