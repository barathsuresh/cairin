# Results

Measured evaluation and benchmark results. Every number comes from a real run; nothing is estimated.

## Chunking (2026-12-28)

Corpus: S3 and IAM guides, 1,554 pages. Settings: 450 tokens per chunk, 60 tokens of overlap, counted with the `bge-small-en-v1.5` tokenizer.

| Measure | Value |
|---|---|
| Chunks | 14,800 (IAM 7,460, S3 7,340) |
| Pages without chunks | 0 |
| Tokens per chunk: 10th percentile / median / 90th percentile | 82 / 287 / 430 |
| Largest chunk | 450 tokens |
| Chunks under 50 tokens | 672 (4.5%) |
| Chunks that repeat the text of another chunk | 298 (2.0%) |
| Chunks that contain part of a split code block | 1,479 (10.0%) |

## Indexing (2026-12-28)

Corpus: S3 and IAM guides, 1,554 pages. Hardware: Apple GPU.

| Run | Time |
|---|---|
| First ingestion, 14,800 chunks | 2 min 46 s |
| Second ingestion, no changes | 4.5 s |

## Retrieval: first check (2026-12-28)

Ten questions from `data/eval/golden.jsonl`, scored on the first six results. A result is correct when both its page and its section are expected. MRR (mean reciprocal rank) is higher when the first correct result is nearer the top.

The questions and their answers were written before the search existed. Reviewing the misses showed that three more sections also answer two of the questions, so they were added. Both answer keys are reported, because the second one was extended after seeing results.

| Search | Hits, original key | MRR, original key | Hits, extended key | MRR, extended key |
|---|---|---|---|---|
| Meaning only (vectors) | 7 / 10 | 0.483 | 9 / 10 | 0.683 |
| Exact words only (BM25) | 6 / 10 | 0.392 | 7 / 10 | 0.492 |
| Hybrid | 8 / 10 | 0.503 | 10 / 10 | 0.703 |

Effect of ignoring common words in the BM25 query (original key):

| Search | Hits before | Hits after | MRR before | MRR after |
|---|---|---|---|---|
| Exact words only (BM25) | 5 / 10 | 6 / 10 | 0.267 | 0.392 |
| Hybrid | 6 / 10 | 8 / 10 | 0.450 | 0.503 |

- After the model had loaded, a hybrid search took between 10 and 24 ms, except for the first one (100 ms).
- Ten questions are too few for firm conclusions. One question changes the hit rate by ten percentage points.

## Guide filter (2026-12-28)

Exact-word search on the same index, with both guides selected, before and after the query was corrected (see `LEARNINGS.md`, entry 6):

| Question | No filter | Filter, before | Filter, after |
|---|---|---|---|
| "How do I lower the cost of KMS requests?" | 2 ms | 2,050 ms | 3 ms |
| "bucket policy access IAM user role S3 object" | 11 ms | 16,800 ms | 12 ms |

## Answers: first trial (2026-12-28)

This was an informal check, not an evaluation. The first full baseline is planned for Phase 5. Model: `qwen3:8b` through Ollama on an Apple M5 with 16 GB of memory, with the thinking step turned off.

Eight questions were sent with a trial script and a draft of the prompt:

| Measure | Result |
|---|---|
| Time for the model to answer | 3.4 to 9.7 s |
| Longest prompt | 2,231 tokens (context limit: 4,096) |
| Questions outside the indexed guides that were declined | 2 of 2 |
| Citations of sources that do not exist | 0 |

Two answers cited a real page that did not support the claim, one in this trial and one in the finished chat UI:

- "How does SSE-KMS differ from SSE-S3?" The answer said that SSE-KMS can use dual-layer encryption. The cited page describes that as a separate option.
- "How do I write a bucket policy that denies requests without HTTPS?", with only the IAM guide selected. None of the six passages mentioned the condition key that the answer used, so the model should have declined. Without the filter, the correct S3 page is the first result.
