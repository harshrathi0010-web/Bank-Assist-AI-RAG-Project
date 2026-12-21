# Lesson 9 · How five words become 384 numbers

**Question** · Why does `ATM se paise nahi nikle` produce exactly 384 numbers?

**Short answer** · Our model, multilingual E5 small, was trained to represent each token with 384 numbers. The sentence changes the values and the number of token rows. Averaging down the rows leaves one value for each of the 384 columns.

## Try it before reading the code

Use PowerShell in the repository root. If `lab evaluate` already worked here, use the same environment. For a new computer follow [Lab setup](../phase-2b-flow.md) first.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab explain --html
Start-Process .\data\local\lab\embedding.html
```

Select column 1 and then column 384. Switch sentences. Each square represents one coordinate. The grid wraps the list so it fits on screen. Its row breaks have no mathematical meaning. The page works offline and contains only three fixed examples.

| Input | Token rows including markers | Final vector |
| --- | ---: | ---: |
| ATM se paise nahi nikle | 12 | 384 |
| The ATM kept my card | 10 | 384 |
| I moved house and need to change my KYC address | 16 | 384 |

## Step 1 · From text to integer IDs

[Encoder.embed](../../bankassist/lab/models.py) prefixes a search question with `query: `. It uses `passage: ` when indexing a passage. This tells E5 which role the text plays.

The tokenizer turns `query: ATM se paise nahi nikle` into these pieces, in order.

```text
<s>   ▁que   ry   :   ▁ATM   ▁se   ▁pais   e   ▁nahi   ▁ni   kle   </s>
 0     41   1294  12  78045   40    19949  13   6037    300   8828    2
```

The symbol `▁` marks a word boundary. `<s>` and `</s>` mark the start and end. A token can be a whole word or part of a word. `paise` became two pieces. The integer 78045 is a lookup key for `▁ATM`. Its magnitude tells us nothing about the meaning of an ATM.

## Step 2 · From IDs to numbers in context

During training, the model learned a table of starting vectors and how to transform them. Given an ID it can look up a row of 384 learned numbers. Position information helps distinguish word order. In 12 transformer layers, self-attention mixes information from other tokens and neural network layers transform each row.

Imagine the two sentences “The ATM kept my card” and “The ATM had no cash.” The word ATM starts from the same vocabulary entry. Its final row can differ because the surrounding words differ. The model has already been trained. A search runs those learned calculations without retraining.

[Inference._run](../../bankassist/lab/models.py) prepares integer arrays for the ONNX model. Its output for our first example has shape `(1, 12, 384)`. Read that as one sentence, 12 token rows and 384 values per row. That gives 4,608 contextual numbers before pooling.

## Step 3 · Calculate one coordinate by hand

Look down column 1 of the final model output. The first three values are about `0.2125212`, `0.2336056` and `0.2133312`. The interactive lesson shows all 12.

1. Add the 12 entries in column 1. The sum is approximately `2.958776`.
2. Divide by 12. The column mean is `0.2465647`.
3. Repeat that operation for the other 383 columns. You now have one vector of 384 means.
4. Find its length by squaring all 384 means, adding those squares and taking the square root. The length is `4.7589231`.
5. Divide every mean by that same length. The first coordinate becomes `0.2465647 / 4.7589231 ≈ 0.0518110`. The resulting vector has length 1, apart from rounding.

The first eight entries from a local run of our pinned model were

```text
[0.051811, -0.006887, -0.046591, -0.089592, 0.069937, -0.031906, -0.020956, 0.032482, …]
```

A coordinate may be negative. A single number has no assigned human label like “fraud” or “cash”. Meaning is distributed across the vector. The final digits can vary with numeric precision and hardware.

### Read the Python calculation

This is the central calculation from `Encoder.pool`. `np` is NumPy.

```python
weights = mask[:, :, None].astype(np.float32)
counts = weights.sum(axis=1)
vectors = (states * weights).sum(axis=1) / counts
norms = np.linalg.norm(vectors, axis=1, keepdims=True)
unit = vectors / norms
```

| Expression | What it does |
| --- | --- |
| `mask[:, :, None]` | Add a trailing axis so one token weight applies to all 384 columns. The shape is now `(1, 12, 1)`. |
| `weights.sum(axis=1)` | Count the active tokens. Padding used to align unequal lengths contributes zero. Start, end and prefix tokens count here. |
| `(states * weights).sum(axis=1)` | Mask padding and sum down the token rows, leaving one sum per column. |
| `/ counts` | Divide each sum by its sentence’s active token count. |
| `np.linalg.norm(..., keepdims=True)` | Compute one length per sentence and keep the axis so division works across all columns. |
| `vectors / norms` | Scale each vector to unit length. The code also checks for an empty mask and a zero length. |

[lesson.py](../../bankassist/lab/lesson.py) calls the same pooling function as search. The CLI uses column numbers 1 to 384. Python uses indices 0 to 383.

## Step 4 · Compare the whole vector with passages

For two unit vectors, multiply matching coordinates and add the 384 products. This dot product equals their cosine similarity. The browser lesson performs an exhaustive comparison with all 15 fictional passages. Normal lab search uses local Qdrant and then combines its ordering with the keyword ranking.

| Vector-only result | Score |
| --- | ---: |
| ATM-01 · ATM withdrawal without cash | 0.8395 |
| ATM-02 · Card retained by the machine | 0.8303 |
| ATM-03 · Finding a terminal identifier | 0.8227 |

A score of 0.8395 is not an 83.95% probability. The first two topics are close. Even the best match mentions a debit the user did not confirm. [Phase 3A](../phase-3-plan.md) asks about that missing fact.

## Why 384 instead of 128, 768 or 1,024?

The chosen E5 model uses a hidden width of 384 and 12 attention heads. Each head works with 32 values at a time in the attention calculation. The model designers chose compatible sizes. The fact that the first example also happens to have 12 tokens is a coincidence.

| Model | Width | Raw bytes per float32 vector |
| --- | ---: | ---: |
| [Multilingual E5 small](https://huggingface.co/Xenova/multilingual-e5-small/blob/main/config.json) | 384 | 1,536 |
| [Multilingual E5 base](https://huggingface.co/intfloat/multilingual-e5-base/blob/main/config.json) | 768 | 3,072 |
| [Multilingual E5 large](https://huggingface.co/intfloat/multilingual-e5-large/blob/main/config.json) | 1,024 | 4,096 |

Each float32 takes four bytes. This table excludes model weights, metadata and index overhead. Smaller widths are possible with an encoder or projection designed for them. For this export we use the entire vector. Cutting off coordinates or padding zeros is not a trained conversion.

The small model is a practical CPU baseline. Extra dimensions cost storage and more operations per comparison. Whether another model helps our Hinglish queries needs a controlled evaluation. For each model, re-embed the passages with its passage prefix, build a fresh index, encode questions with that same model and compare accuracy, speed and storage on the same unseen questions. Even models of equal width can use incompatible coordinate systems.

## Practice in PowerShell

```powershell
.\.venv\Scripts\python.exe -m bankassist lab explain "ATM se paise nahi nikle" --column 1
.\.venv\Scripts\python.exe -m bankassist lab explain "The ATM kept my card" --column 384
$result = .\.venv\Scripts\python.exe -m bankassist lab explain --full | ConvertFrom-Json
$result.vector.Count
$result.vector[0]
```

Predict the last two outputs before running them. You should get `384` and approximately `0.051811`. Use fictional examples only. Terminals can retain command history. The CLI prints the chosen text and token details. The HTML export accepts only built-in examples.

**References** · [E5 prefixes, mean pooling and normalization](https://huggingface.co/intfloat/multilingual-e5-small) · [Exact ONNX revision](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78) · [Lab search flow](../phase-2b-flow.md)
