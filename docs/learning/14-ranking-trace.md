# Lesson 14 · Follow a question through BankAssist

[Phase 4D maths exercise](13-ranking.md) · [Phase 4E experiment](../phase-4e.md) · [Code](../../bankassist/policy/ranking.py)

Try predicting the correct PDF passage for two questions.

> A01. ATM gave nothing. When must the debit be reversed?
>
> A02. ATM gave nothing. Is there compensation for a late reversal?

The incident is identical. The first asks about timing, labelled S9/Q20 in our exercise. The second asks about compensation, labelled S9/Q21. Neither query establishes a real customer's entitlement.

## 1. See the actual calculation

From the existing study environment in PowerShell, with the verified Phase 4 PDF index, run this command.

```powershell
$py = ".\.venv\Scripts\python.exe"
$q = "ATM gave nothing. When must the debit be reversed?"
& $py -m bankassist policy search $q --explain --limit 2
```

Look at `expansion`, `trace`, `ranking.gap` and `hits` in that order. On our snapshot the first two trace rows were as follows.

| Passage | E5 rank | BM25 rank | Vector part | Keyword part | Bonus | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S9/Q20 | 5 | 1 | 0.4500 | 0.3500 | 0.40 | **1.2000** |
| S1/1(a) | 1 | 4 | 0.6500 | 0.2625 | 0 | **0.9125** |

`--limit 2` limits the output, including the trace. The algorithm still compares the entire eligible candidate pool. Only use invented questions. Your terminal can save command history.

## 2. Query expansion bridges two vocabularies

The user says “when” and “reversed”. A document may use “time limit” and “recredit”. A literal keyword search can miss that connection.

1. [retrieval.py](../../bankassist/policy/retrieval.py) screens the query and derives product clues. The CLI selects eligible ATM passages.
2. [vocabulary.py](../../bankassist/policy/vocabulary.py) normalises the wording, looks for concept patterns and selects `timing`. The same concept can come from `kab` or `कब`.
3. `expand()` appends `time limit recredit calendar days` to the lexical search. [BM25](../../bankassist/search.py) scores matching words using their frequency, rarity in the eligible corpus and passage length.
4. [index.py](../../bankassist/policy/index.py) embeds the original question with multilingual E5. The PDF passages have precomputed 384-coordinate embeddings. With unit-length vectors, cosine similarity is their dot product. If a document has two chunks, its best chunk supplies the parent score.

Why keep the dense question unchanged? Adding technical words could move its vector away from the user's original meaning. Separate inputs let us inspect what helped. Expansion can also mislead. A clue never fills in a confirmed transaction fact.

## 3. Weighted reciprocal rank fusion

A BM25 score of 9 and a cosine score of 0.82 use different scales. We combine positions instead. For a passage at one-based rank r, define its vote as `(K+1)/(K+r)` with `K=8`. A passage absent from a list receives zero.

| Position | Vote |
| --- | ---: |
| 1 | 9/9 = 1.0000 |
| 2 | 9/10 = 0.9000 |
| 4 | 9/12 = 0.7500 |
| 5 | 9/13 ≈ 0.6923 |
| Missing | 0 |

Standard reciprocal rank fusion sums `1/(K+r)` over lists. Our weighted version multiplies each vote by its channel weight and normalises rank one to 1. The common factor 9 preserves the fusion order. It matters when adding the separate concept bonus. Larger K values flatten rank differences. The constant and weights are experimental choices.

```python
vector = 9 / (8 + 5)
keyword = 9 / (8 + 1)
fused = 0.65 * vector + 0.35 * keyword
print(round(fused, 4))  # 0.8
```

The terms `0.65` and `0.35` weight the two searchers. `weights()` builds dictionaries keyed by passage ID. `enumerate(ordered, 1)` starts counting at 1. `votes.get(key, 0)` gives zero for a missing result. The union includes candidates appearing on either list. The first ten fused candidates survive. A later reranker cannot recover a passage excluded at this step.

## 4. Reranking adds a second signal

`facets()` inspects a document heading and text for its purpose. A match adds 0.40 once. The target label and case ID never enter this calculation.

- Q20 gets `0.65 × 9/13 + 0.35 × 9/9 + 0.40 = 1.20`.
- The general ATM failure row gets `0.65 × 9/9 + 0.35 × 9/12 + 0 = 0.9125`.
- The gap between the two is `1.20 − 0.9125 = 0.2875`.

Before the bonus, Q20 scored less than the general failure row. The extra signal changes which document the executive opens first. Equal totals break by dense vote and then stable ID. A small gap can flag a close call. A score of 1.20 does not mean 120% accuracy. Only a labelled evaluation can measure accuracy.

## 5. How a cross-encoder differs

A bi-encoder such as E5 encodes each side independently. We can calculate passage vectors once and reuse them. A cross-encoder takes the question and one passage together, so attention can relate a word in the question to a word in that specific passage. A scoring head returns a relevance score for the pair.

```python
# Conceptual example with a loaded model and fictional candidates
scores = model.score(question, [first_passage, second_passage])
best_index = max(range(len(scores)), key=scores.__getitem__)
```

The [local implementation](../../bankassist/lab/models.py) returns logits. Only their ordering matters here. Six eligible candidates mean six pairs. With batches of two, that takes three calls to `model.score`. Our optional experiment supplies the topic, heading and first 48 words of each passage. A singleton skips the model. Invalid counts, NaN and infinity fail the comparison.

The function names can be confusing. `rank()` performs fusion and the concept bonus in normal search. `rerank()` is the optional cross-encoder comparison used by `policy evaluate-ranking --cross`. It ranks the same fused pool separately. Its logits are never added to the default score. The tested cross-encoder reached 32/48 first hits, compared with 39/48 for the default on that set. Its extra cost and this result led us to keep it optional on the 8 GB laptop. The model does not generate banking replies.

## 6. Which Python files execute?

A Python import loads definitions. A function body runs when called. Follow only the path for the command you chose.

| Command or step | File and entry point | Job |
| --- | --- | --- |
| `python -m bankassist` | [__main__.py](../../bankassist/__main__.py) → `main` | Read command-line options and select the policy handler. |
| `policy search` | [policy/__init__.py](../../bankassist/policy/__init__.py) → `register` and `run` | Screen the query, verify the snapshot and open the selected search method. |
| Candidate scoring | [ranking.py](../../bankassist/policy/ranking.py) → `rank` | Call vocabulary, BM25 and dense search. Construct votes, score the pool and optionally show the calculation. |
| Vocabulary lookup | [vocabulary.py](../../bankassist/policy/vocabulary.py) → `concepts`, `expand`, `facets` | Choose words for BM25 and inspect each candidate's purpose. |
| `policy evaluate-ranking` | [ranking_eval.py](../../bankassist/policy/ranking_eval.py) → `run`, `evaluate`, `retrieval_pass` | Compare original search, filters and new scoring. Run `cross_pass` only with `--cross`. |
| Additional public questions | [phrasing.py](../../bankassist/policy/phrasing.py) → `examples` | Check separate wording and match provisional labels to eligible documents for grading. Skip private runs. |
| Phase 4D output | [ranking_report.py](../../bankassist/policy/ranking_report.py) → `render` | Embed metrics and permitted public prompts in the offline ranking report. |
| Confirmed desk lookup | [lookup.py](../../bankassist/policy/lookup.py) → `make_lookup` | Use a fixed query after confirmation and check source compatibility. The default desk never selects the trial vocabulary. |
| `policy audit` | [audit.py](../../bankassist/policy/audit.py) → `run`, `inputs`, `benchmark`, `publish` | Check inputs, replay the guided controls and compare both rankers on identical evidence. |
| Private audit only | [ballots.py](../../bankassist/policy/ballots.py) → `reviewed` | Match reviewer rows, preserve original votes and verify dispute decisions. |
| Paired comparison | [audit_metrics.py](../../bankassist/policy/audit_metrics.py) → `paired` then `grade` | Reuse one vector search across both methods. Only the grader receives the expected passage. |
| Candidate method | [trial.py](../../bankassist/policy/trial.py) → `trial_concepts` | Try additional wording without changing the default in the local desk. |
| Phase 4E output | [audit_report.py](../../bankassist/policy/audit_report.py) → `render` | Build the offline comparison, including stops, warnings and failures. |
| `python -m pytest` | [test_ranking.py](../../tests/test_ranking.py) and [test_audit.py](../../tests/test_audit.py) | Run offline tests. Neither file participates in a normal search. |

## 7. Predict, run and explain

```powershell
$q = "Where do I open a case for an unsuccessful ATM withdrawal?"
foreach ($method in 'ranked','trial') {
    & $py -m bankassist policy search $q --method $method --explain --limit 2
}
```

The old clue was `dispense` because of “withdrawal”. The trial recognises “open a case” as `complaint`. On the measured snapshot, the intended Q18 moved from fourth to first. Repeat with `"UPI se paise kat gaye"`. Both methods should request clarification before searching. That is a separate decision from how to order a list of documents.
