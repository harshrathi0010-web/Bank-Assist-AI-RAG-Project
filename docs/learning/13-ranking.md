# Lesson 13 · Why the ATM timing FAQ moved to first place

[Phase 4D results and setup](../phase-4d.md) · [Previous lesson](12-evaluation.md) · [Python implementation](../../bankassist/policy/ranking.py)

Start with the question from the earlier dashboard.

> ATM gave nothing. When must the debit be reversed?

A01 asks about timing. A02 changes just the goal to compensation for a late reversal. Both refer to a failed ATM withdrawal. Which part of the question would you use to distinguish those two searches?

## 1. Follow the call

In the project root, try both methods with the same question.

```powershell
$py = ".\.venv\Scripts\python.exe"
$q = "ATM gave nothing. When must the debit be reversed?"
& $py -m bankassist policy search $q --method hybrid --limit 5
& $py -m bankassist policy search $q --method ranked --limit 5
```

[The command handler](../../bankassist/policy/__init__.py) screens the text, derives the product, filters eligible passages and opens the verified index. Both CLI calls see six ATM passages on the test snapshot. The old filtered search placed S9/Q20 fifth. The earlier unfiltered dashboard left it outside the top five entirely.

The new path calls `rank(query, passages, dense)`. The first argument holds the wording, the second holds eligible PDF passages, and the third is a callable that queries E5 and the local vector index. There is no argument for the expected answer.

## 2. Understand what each search sees

[The vocabulary](../../bankassist/policy/vocabulary.py) detects `when` in an ATM question. It selects `timing`. BM25 searches the normalised question plus `time limit recredit calendar days`. This lets the words in the document contribute even when the executive used different wording. E5 encodes the original question with the existing 384-dimensional model. Its job here is to order passages by semantic similarity.

Try this smaller example without loading any model. PowerShell passes the whole Python block to the virtual environment.

```powershell
@'
from bankassist.policy.vocabulary import concepts, expand

for text in ["ATM mein paisa kab aayega?", "ATM late reversal compensation?"]:
    clue = concepts(text, "atm")
    print(clue)
    print(expand(text, clue))
'@ | & $py -
```

The loop produces `timing` and `compensation`. The result of `concepts` is a tuple. A one-item tuple like `("timing",)` has a trailing comma. An empty tuple means the vocabulary found no usable clue. The ranker can still search and display a review flag.

## 3. Calculate the scores by hand

BM25 and dense similarity have different scales. We use their positions. For position `r`, the vote is `9 / (8 + r)`. A missing result contributes zero. A first-place result contributes 1 and a second-place result contributes 0.9. The words `time limit` in Q20's heading match the query concept.

```python
score = 0.65 * vector_vote + 0.35 * keyword_vote + 0.40 * matched
```

`matched` is a Boolean. Python treats `True` as 1 and `False` as 0 in this arithmetic. These weights were chosen for a small research corpus. They are adjustable engineering choices. A score can exceed 1.

| Passage | E5 position | Expanded BM25 position | Calculation | Final position |
| --- | ---: | ---: | --- | ---: |
| S9/Q20 · timing | 5 | 1 | 0.65 × 9/13 + 0.35 × 1 + 0.40 = 1.2000 | 1 |
| S1/1(a) · cash failure | 1 | 4 | 0.65 × 1 + 0.35 × 9/12 = 0.9125 | 2 |
| S9/Q18 · complaint | 2 | 2 | 0.65 × 0.9 + 0.35 × 0.9 = 0.9000 | 3 |

The score gap is `1.2000 − 0.9125 = 0.2875`. This explains the `gap` in the CLI output. It does not measure the probability of a correct answer. A confident ordering can still be wrong.

## 4. Read your own experiment

After running `policy evaluate-ranking`, inspect the issued rankings from PowerShell.

```powershell
@'
import json
from pathlib import Path

path = Path("data/local/policy/ranking.json")
report = json.loads(path.read_text(encoding="utf-8"))
for dataset, key, language in [(report, "A01", "en"), (report["phrasing"], "X11", "hinglish")]:
    row = next(r for r in dataset["rows"] if r["case"] == key and r["language"] == language)
    print(key, row["clues"], row["review"], row["rank"])
'@ | & $py -
```

`Path` points to your local report. `json.loads` converts JSON into Python dictionaries and lists. `next` returns the first row satisfying both conditions. Each rank is a position from 1 to 5 or `None`. The latter means the evaluator found no target in the returned five, including cases where search stopped.

On the measured snapshot A01 went from `None` to 1. X11 mentions sending UPI funds to a cousin in Hinglish. The screen requested clarification about the payment type and skipped search. That counts as a retrieval miss. A reviewer can still consider the clarification appropriate. Evaluate routing and evidence ranking separately.

**Exercise**. Replace A01 with A02 and predict the clue before running the block. Then inspect X04 in Hindi. The expected escalation passage dropped from first to second. Determine whether the leading clue describes filing the initial complaint or escalating an unanswered complaint. Write down a new fictional counterexample before proposing any change to the vocabulary.
