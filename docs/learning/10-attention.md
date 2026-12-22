# Lesson 10 · What does the ATM token attend to?

Start with [Lesson 9](09-embeddings.md) if the jump from token IDs to 384 numbers is unfamiliar. This lesson looks inside one attention head, then follows the completed sentence vector to search.

## Two different uses of the word query

| Step | What is compared? | What comes out? |
| --- | --- | --- |
| Self-attention | One token’s query row with every key row in that same sentence | A weighted mixture of value rows for each token |
| Vector search | The completed question embedding with each stored passage embedding | A ranking of similar passages |
| Draft review | Confirmed facts with a fictional handbook row | A question, referral, urgent response or draft for review |

BankAssist uses E5 to encode the question and each passage separately. During the initial vector search, the question’s individual tokens never attend directly to the passage tokens. The optional cross-encoder in the comparison lab has a different job. It reads paired inputs to rescore a shortlist.

## 1 · Work through three tokens on paper

Use **ATM · cash · missing** as three pretend tokens. To make arithmetic manageable, give each token two invented coordinates. The real tokenization, learned weights and biases differ.

$$
X=\begin{bmatrix}1&0\\0&1\\1&1\end{bmatrix}
\quad
W_Q=\begin{bmatrix}1&0\\0&1\end{bmatrix}
\quad
W_K=\begin{bmatrix}1&0\\1&1\end{bmatrix}
\quad
W_V=\begin{bmatrix}2&0\\0&1\end{bmatrix}
$$

Each row of $X$ describes one token. Each $W$ transforms those rows. Models learn their projection weights in training. Here the matrices are fixed by hand and all biases are zero.

- **Query** $Q$ represents what a token is looking for.
- **Key** $K$ supplies a vector to compare with a query.
- **Value** $V$ supplies the information to mix once the weights are known.

$$
Q=XW_Q=\begin{bmatrix}1&0\\0&1\\1&1\end{bmatrix}
\quad
K=XW_K=\begin{bmatrix}1&0\\1&1\\2&1\end{bmatrix}
\quad
V=XW_V=\begin{bmatrix}2&0\\0&1\\2&1\end{bmatrix}
$$

For instance, multiply the last row of $X$ by the first column of $W_K$. We get $1(1)+1(1)=2$. Multiplying that same row by the second column gives $1(0)+1(1)=1$. The key for “missing” is $[2,1]$.

### Compare every query against every key

Transposing $K$ puts its rows into columns. A row of $Q$ times one of those columns is a dot product. A $3\times2$ matrix times a $2\times3$ matrix gives a $3\times3$ table.

$$
QK^\top=\begin{bmatrix}1&1&2\\0&1&1\\1&2&3\end{bmatrix}
$$

Read across the first row. The ATM query is $[1,0]$. Its dot product with the “missing” key is $1(2)+0(1)=2$. We divide all the scores by $\sqrt{d_k}$, where $d_k$ is the number of coordinates in one key. This helps keep dot products from growing too large as the key width increases.

### Convert scores to weights, then mix values

The first scaled row is $[0.7071,0.7071,1.4142]$. Softmax exponentiates the scores and divides each exponential by their sum. The ATM query’s weight for “missing” is

$$
\frac{e^{1.4142}}{e^{0.7071}+e^{0.7071}+e^{1.4142}}\approx 0.50349
$$

Weights sum to one across each row. These are attention weights within one head. They don't measure customer intent or policy confidence.

| Key | Weight | Value | Weighted contribution |
| --- | ---: | --- | --- |
| ATM | 0.248255 | [2, 0] | [0.496510, 0] |
| cash | 0.248255 | [0, 1] | [0, 0.248255] |
| missing | 0.503490 | [2, 1] | [1.006980, 0.503490] |
| **Sum** | **1.000000** | | **[1.503490, 0.751745]** |

This gives one output row from one head. Perform the same calculation for cash and missing to produce the full matrix.

$$
Z=\operatorname{softmax}_{\text{row}}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V
$$

In [attention.py](../../bankassist/lab/attention.py) NumPy uses `@` for matrix multiplication. `swapaxes(-1, -2)` transposes the last two dimensions independently for every head. Subtracting each row maximum before exponentiating helps avoid overflow and leaves the softmax unchanged.

```python
scores = (q @ k.swapaxes(-1, -2)) / np.sqrt(float(q.shape[-1]))
weights = np.exp(scores - scores.max(axis=-1, keepdims=True))
weights /= weights.sum(axis=-1, keepdims=True)
output = weights @ v
```

This example uses unpadded sequences. In padded batches the E5 model applies an attention mask and [Encoder.pool](../../bankassist/lab/models.py) excludes padding again during averaging.

## 2 · See the actual E5 calculation

The fixed ATM question is `ATM se paise nahi nikle`. Including `query: ` and the start and end markers, it has 12 token positions. E5 small has 12 layers, 12 heads per layer and a 384-wide hidden state. The match between these 12 tokens and the 12 heads is coincidental. A longer question changes the token count.

| Stage, omitting the batch axis | Shape |
| --- | --- |
| Layer input $X$ | 12 × 384 |
| Full query, key or value projection | 12 × 384 |
| Q, K or V for one head | 12 × 32 |
| Scores and row-normalized weights for one head | 12 × 12 |
| One head’s output | 12 × 32 |
| All heads concatenated | 12 × 384 |

Real E5 uses learned projections including biases. The result goes through the output projection, residual connections, normalization and feed-forward layers. Once the encoder finishes all layers, we use masked averaging and length normalization to produce one 384-coordinate vector.

**Measured example.** In layer 1, head 1, pick `▁ATM` as the query and its own key. The 32-term dot product was about 5.3110. Dividing by $\sqrt{32}$ gives 0.9389. After softmax over the 12 keys, that key had about 6.97% of the weight. The head’s first output coordinate, summing contributions from all 12 values, was approximately −0.048643. One head’s weights do not establish why the final retrieval result won.

The generator exposes intermediate tensors on an **in-memory copy** of the pinned model. It checks the recomputed weights and context vectors for all 12 heads against ONNX Runtime before writing the HTML. The cached model and the Qdrant index are unchanged. The HTML contains example activations, not the model weights. The numeric results can vary slightly across computers.

### Try both calculations in PowerShell

Use your existing [lab environment](../phase-2b-flow.md). The first command prints the small example. The extra package is only for regenerating the optional interactive lesson. If you already have the exported page, it opens offline without Python.

```powershell
.\.venv\Scripts\python.exe -m bankassist lab attention
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: onnx==1.20.1
.\.venv\Scripts\python.exe -m bankassist lab attention --html
Start-Process .\data\local\lab\attention.html
```

Select **Real E5 layer 1** and choose head 1. Try head 4 with the same query token. The weights change. The search scores below stay fixed because the selector shows a single part of a computation that already used all heads.

## 3 · Compare complete vectors using cosine

For nonzero vectors $u$ and $p$, cosine similarity is their dot product divided by the product of their lengths.

$$
\cos(u,p)=\frac{\sum_i u_i p_i}{\sqrt{\sum_i u_i^2}\sqrt{\sum_i p_i^2}}
$$

Try $u=[3,4]$ and $p=[4,3]$. The dot product is $3(4)+4(3)=24$. Both lengths are 5. Their cosine is $24/25=0.96$. Doubling either vector leaves the cosine unchanged. A score of 1 means the directions match, 0 means perpendicular and −1 means opposite directions.

After normalizing both vectors to length 1, cosine reduces to their dot product. Our lab adds **384 products** for each comparison. On the ATM example the vector-only scores for the first two passages were 0.839454 for ATM-01 and 0.830261 for ATM-02. They are close. The winning passage cannot establish whether the account was debited.

## 4 · Where the models run in BankAssist

| When | Code | Purpose |
| --- | --- | --- |
| `lab setup` | [index.build](../../bankassist/lab/index.py) | E5 embeds 15 fictional topics with the `passage: ` prefix and stores the vectors in local Qdrant. |
| `lab search` or eligible intake | [The dense search function](../../bankassist/lab/__init__.py) | E5 encodes the `query: ` text on the CPU using the pinned quantized ONNX export. |
| Retrieve | [index.nearest](../../bankassist/lab/index.py) and [Experiment.compare](../../bankassist/lab/ranking.py) | Qdrant ranks by cosine. Reciprocal rank fusion combines dense and BM25 ranks. |
| Review | [intake.assess](../../bankassist/lab/intake.py) and [evidence.check](../../bankassist/lab/evidence.py) | Verify operator facts, the matching fictional row and its conditions. |
| Optional wording | [wording.choose](../../bankassist/lab/wording.py) | SmolLM2 scores A versus B for a greeting after a valid match. It receives the synthetic topic title and two openings. |

Why E5 small? Our corpus is English, while example questions include Hindi and Hinglish. One multilingual space helps match meaning across languages. The small export keeps this lab practical on a CPU. In our 15 challenge prompts, BM25 alone got 6 first hits right, vector retrieval got 13 and hybrid got 14. These small development sets cannot establish performance on real tickets.

**Practice** · In the toy example, use the cash query $[0,1]$. Its raw scores should be $[0,1,1]$. Recalculate the output. Verify your result of approximately $[1.197776,0.802224]$ in the browser.

**Sources** · [Attention Is All You Need, section 3.2](https://arxiv.org/html/1706.03762v7) · [E5 model configuration](https://huggingface.co/Xenova/multilingual-e5-small/blob/main/config.json) · [E5 usage instructions](https://huggingface.co/intfloat/multilingual-e5-small) · [Cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html) · [Qdrant vector metrics](https://qdrant.tech/documentation/concepts/collections/)
