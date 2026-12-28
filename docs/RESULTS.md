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

## Retrieval and answers

No evaluation has been run yet. The first retrieval measurements are planned for Phase 3, and the full baseline for Phase 5.
