# Phase 2B · How BankAssist finds a passage

**Start with one question.** A customer says “ATM se paise nahi nikle”. The English phrase “cash not dispensed” is absent. Can search rank a withdrawal without cash above a swallowed card? In the local experiment, hybrid search ranked the no-cash example first. The optional reranker put the swallowed-card example first.

[Project status](../GPT.md) · [Phase 2 plan](phase-2-plan.md) · [RBI PDF exercise](retrieval.md) · [Python walkthrough](learning/08-python-in-action.md)

## Two collections, two different uses

| What runs today | Inputs | Output |
| --- | --- | --- |
| `prepare`, `review`, `search`, `benchmark` | Local PDF snapshots. Four supported layouts yielded 14 candidate passages. | Inspect a real PDF, a row or an FAQ with source references. The search is lexical. |
| `lab setup`, `lab search`, `lab evaluate` | 15 invented descriptions across ATM, UPI, cards, KYC and fraud awareness. | Compare four ways to rank the same fictional topics. No bank documents, approved scripts or customer records enter the vector collection. |

The lab exercises the search design. Its scores cannot be transferred to the PDF collection. No command sends a reply to a customer.

## 1. Build the search inputs

```mermaid
flowchart TD
    A[Registered banking documents] --> B{Pinned and verified?}
    B -->|No| C[Skip or reject]
    B -->|Yes| D[Native pages]
    D --> E{Supported layout?}
    E -->|No| F[Manual review]
    E -->|Yes| G[Candidate rows and FAQs]
    G --> H[Local BM25 with citations]
    G -.-> I[Policy review pending]
    J[15 synthetic descriptions] --> K[Lab BM25]
    J --> L[Multilingual E5]
    L --> M[Local Qdrant]
```

The dotted line marks work still required. Current vector indexing accepts only the fixed [synthetic descriptions](../bankassist/lab/fixtures.py). It never reads `data/local/passages.json`. The original document workflow can be used without the lab packages.

## 2. Follow one lab query

```mermaid
flowchart TD
    A[Synthetic query] --> B{Stop or clarify?}
    B -->|Yes| C[Return a reason with no hits]
    B -->|No| D{Index metadata valid?}
    D -->|No| E[Stop and check index]
    D -->|Yes| F[BM25 keywords]
    D -->|Yes| G[E5 query vector]
    G --> H[Qdrant cosine search]
    F --> I[Reciprocal rank fusion]
    H --> I
    I --> J[Up to five topic IDs]
    J --> K[Show hybrid order]
    J -->|Optional| L[Cross-encoder comparison]
```

| Step | What the Python code does |
| --- | --- |
| 1 · Check the input | [stop_reason()](../bankassist/lab/ranking.py) can return `urgent_review`, `outside_scope`, `clarify_payment_type` or `insufficient_evidence` before any model load. These are simple demonstration rules. They can miss real incidents. |
| 2 · Check the corpus | [verify_index()](../bankassist/lab/index.py) checks the full set of point IDs, topics, access labels and revision. A mismatch stops the experiment. This metadata check is local and provides no user authentication. |
| 3 · Find words | [BM25](../bankassist/search.py) ranks by keyword frequency, rarity and document length. It uses the earlier English vocabulary rules. A lone channel such as ATM is too general. |
| 4 · Find related meanings | [Encoder](../bankassist/lab/models.py) uses the same multilingual model for documents and queries. It prefixes each input according to its role, averages non-padding tokens and normalises the 384 values. Qdrant ranks by cosine similarity with scope and optional topic filters. |
| 5 · Combine rankings | [fuse()](../bankassist/lab/ranking.py) adds `1 / (60 + rank)` for each result list containing a topic. A topic at ranks 1 and 2 receives `1/61 + 1/62`. A topic absent from one list gets no points from that list. Ties favour vector order and then ID. |
| 6 · Compare the reranker | The optional cross-encoder scores each of the top five query and passage pairs together. Its separate ranking leaves the hybrid order intact. It cannot recover a passage outside that shortlist. |
| 7 · Measure | [evaluate.py](../bankassist/lab/evaluate.py) compares rankings on the same prompts without passing target labels or topic filters to search. It also checks cases that should stop before retrieval. |

## 3. Run it on Windows

Use Command Prompt in a current checkout with `bankassist/lab/`. If the previous study folder has pending changes, keep them separate. After checking `git status -sb` in a clean checkout, `git pull --ff-only origin main` brings in this update.

Run once. If `.venv` already exists and the standard project checks pass, you can skip the first line.

```bat
py scripts\setup.py
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lab.txt
.venv\Scripts\python.exe -m bankassist lab setup
```

The optional packages are in [requirements-lab.txt](../requirements-lab.txt). Setup fetches about **271 MB** of model files from Hugging Face and verifies file sizes and SHA-256 digests. Weights and vectors stay under `data/local/lab/` and are ignored by Git. No API key, Docker, GPU or cloud database is required. Use a 64-bit CPU environment. The reranker export targets AVX2. Rerunning setup reuses valid model files and replaces the same point IDs.

Run a search and a comparison. After setup these commands use local files only. Use invented prompts since terminal history may save commands.

```bat
.venv\Scripts\python.exe -m bankassist lab search "ATM se paise nahi nikle"
.venv\Scripts\python.exe -m bankassist lab search "एटीएम से पैसे नहीं निकले" --topic atm
.venv\Scripts\python.exe -m bankassist lab search "ATM se paise nahi nikle" --rerank
.venv\Scripts\python.exe -m bankassist lab search "UPI se paise kat gaye"
.venv\Scripts\python.exe -m bankassist lab evaluate
```

For Linux or macOS use `python3` for the initial setup and `.venv/bin/python` for the other commands where compatible CPU wheels are available.

### What to look for

- In the first example, `rankings.bm25` was empty. Both `vector` and `hybrid` began with `ATM-01`, the withdrawal without cash. The English titles are in `candidates`.
- With `--rerank` the comparison ranked `ATM-02` first. The model confused cash not coming out with the machine retaining the card. This is one reason the default uses the hybrid order.
- The vague UPI debit returns `clarify_payment_type`. A support executive would still need to establish authorisation and payment type. The lab cannot decide who is eligible for any action.
- Run `.venv\Scripts\python.exe -m pytest -q` for the software tests. Model weights are unnecessary for pytest. The optional runtime tests use a temporary local database and controlled vectors.

## 4. Results from the local CPU run

**21 December 2026** · 15 synthetic topics · 45 answerable prompts · 12 separate stop checks. Each prompt has one intended topic. “First” counts correct first results. “Top five” counts how often the expected topic was present anywhere in the first five.

| Method | Development first | Development top five | Challenge first | Challenge top five | Median development time |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 14/30 | 14/30 | 6/15 | 7/15 | 0.06 ms |
| Vector | 29/30 | 30/30 | 13/15 | 15/15 | 8.98 ms |
| **Hybrid** | **30/30** | **30/30** | **14/15** | **15/15** | **9.07 ms** |
| Hybrid plus reranking | 28/30 | 30/30 | 13/15 | 15/15 | 104.33 ms |

The development group covers ten topics, each asked in English, Hindi and Hinglish. The challenge group asks about the five other topics in all three languages. Both groups search the same 15 descriptions. All questions are visible to developers. This is a small engineering comparison. Independent, policy-reviewed evaluation is still outstanding.

| Challenge language | BM25 first | Vector first | Hybrid first | Reranked first |
| --- | ---: | ---: | ---: | ---: |
| English | 2/5 | 5/5 | 5/5 | 5/5 |
| Hindi | 0/5 | 5/5 | 5/5 | 5/5 |
| Hinglish | 4/5 | 3/5 | 4/5 | 3/5 |

**Inspect the failure.** “Credit card ka agla bill kab banega” should lead to `CARD-03`, the billing cycle. Hybrid search put `CARD-02`, a declined purchase, first and `CARD-03` second. Keep that example as a regression case. Reranking also made some Hinglish results worse. Leave it optional.

All 12 predefined stops produced the expected status with no ranked hits. A dozen examples cannot establish fraud-detection coverage. Each evaluation replaces `data/local/lab/evaluation.json` with the fixed questions, expected IDs, returned rankings, model revisions, per-language counts, stop outcomes and warm timings. Timings exclude program startup, model loading, index validation and terminal output. Reranking time includes both retrieval branches and fusion. Results can vary across machines.

## 5. What remains before customer drafting

1. Collect fresh paraphrases, ambiguous complaints and wrong-product examples. Investigate the billing-cycle miss without optimising against the final evaluation set.
2. Obtain evidence review for each real passage, including institution, effective dates, versions, permissions and table conditions. Keep the five unsupported PDF layouts and unreviewed OCR out of the vector index.
3. On approved evidence, repeat the comparison with original document, page and row citations. Evaluate wrong rows, urgent routing and abstention on separate test cases. Check the [acceptance criteria](acceptance-tests.md) before proposing generated replies.

### Implementation references

- [Multilingual E5 model and pooling instructions](https://huggingface.co/intfloat/multilingual-e5-small) · [pinned ONNX export](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78)
- [Qdrant Python client, local mode](https://github.com/qdrant/qdrant-client#local-mode)
- [Multilingual cross-encoder](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1/tree/1427fd652930e4ba29e8149678df786c240d8825)
