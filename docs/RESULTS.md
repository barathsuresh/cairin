# Results

Measured evaluation and benchmark results. Every number comes from a real run; nothing is estimated. Within each part, the newest results are first.

## Contents

- [Summary](#summary)
- [Evaluation on the full corpus](#evaluation-on-the-full-corpus)
  - [Compressed reranking model in the application (2027-01-01)](#compressed-reranking-model-in-the-application-2027-01-01)
  - [Coverage and robustness (2026-12-30)](#coverage-and-robustness-2026-12-30)
  - [Final local benchmark (2026-12-29)](#final-local-benchmark-2026-12-29)
- [Early development](#early-development)
  - [First evaluation (2026-12-28)](#first-evaluation-2026-12-28)
  - [Answers: first trial (2026-12-28)](#answers-first-trial-2026-12-28)
  - [Guide filter (2026-12-28)](#guide-filter-2026-12-28)
  - [Retrieval: first check (2026-12-28)](#retrieval-first-check-2026-12-28)
  - [Indexing (2026-12-28)](#indexing-2026-12-28)
  - [Chunking (2026-12-28)](#chunking-2026-12-28)

## Summary

Results for the three question sets on the full corpus (33 guides, 136,527 chunks). 109 questions can be answered from the documents, and 19 should be declined.

| Setup | Correct, manual review | Declined, as it should | Median time |
|---|---|---|---|
| `gemma4:31b` on a rented GPU, 12 passages | 104 / 109 | 19 / 19 | 7.5 to 7.7 s |
| `qwen3:8b` on a laptop, 6 passages, golden set only | 44 / 52 | 7 / 8 | 5.3 s |

### Terms

| Term | Meaning |
|---|---|
| Hit | At least one expected section is among the results |
| Recall | Share of all expected sections that were found |
| MRR | Mean reciprocal rank: 1 if the first result is always correct, lower if correct results come later |
| Automatic check | The answer contains the expected value or name |
| Manual review | One reader, an AI assistant (Claude), compared the answer with its sources |
| Median, 95% | Half, or 95%, of the answers were faster |

## Evaluation on the full corpus

### Compressed reranking model in the application (2027-01-01)

The application uses the compressed version (8 bits, 23 MB) of the reranking model when the computer has no GPU (decision 18). Both versions sorted the same stored candidates for 105 questions, and the first 12 results were scored. The candidates came from an index in PostgreSQL with the same documents.

| Computer | Version | Correct section found | MRR | Median time | Longest time |
|---|---|---|---|---|---|
| Linux container, 4 processors | Full | 98 / 105 | 0.740 | 1.20 s | 1.42 s |
| **Linux container, 4 processors** | **Compressed (adopted)** | **98 / 105** | **0.717** | **0.27 s** | **0.45 s** |
| **Apple M5 with GPU** | **Full (kept)** | **98 / 105** | **0.740** | **0.12 s** | **0.15 s** |
| Apple M5, processor only | Compressed | 97 / 105 | 0.725 | 0.21 s | 0.35 s |

The compressed version gives slightly different scores on the two computers, although the file is the same. The last row was measured with a trial script, and the others that use the compressed version with the finished code.

All 128 questions were then answered with the compressed version, the local index, 12 passages, and Gemma 4 31B on Amazon Bedrock (one run, automatic checks):

| Set | Correct | Declined, as it should | Hit rate | MRR |
|---|---|---|---|---|
| golden | 50 / 52 | 8 / 8 | 0.962 | 0.722 |
| coverage | 38 / 40 | 5 / 5 | 0.950 | 0.779 |
| robustness | 17 / 17 | 6 / 6 | 0.882 | 0.639 |
| **Total** | **105 / 109** | **19 / 19** | | |

With the full version, the same model and settings also gave 105 and 19 (run of 2026-12-31).

### Coverage and robustness (2026-12-30)

Two new question sets, run with `gemma4:31b` and 12 passages on the full corpus (33 guides, 136,527 chunks). The sections in the answer keys were found by scanning the pages for each fact, not with the search. Both files were fixed before their first run and were not changed after it. No setting was tuned on them, so they are an independent test of the configuration chosen in decision 12.

- `coverage.jsonl`: 45 questions. Two for each of the 11 guides that had no question before, one more for each of the 18 guides that had only one or two, and 5 that the documents cannot answer.
- `robustness.jsonl`: 23 questions with spelling mistakes, false assumptions, attempts to manipulate the model, follow-ups, and topics close to the documents but not in them.

| Measure | Coverage | Robustness |
|---|---|---|
| Search: at least one expected section in 12 results | 38 / 40 | 15 / 17 |
| Search: MRR | 0.799 | 0.638 |
| Correct, automatic check | 37 / 40 | 17 / 17 |
| Correct, manual review | 37 / 40 | 17 / 17 |
| Declined, although answerable | 1 / 40 | 0 / 17 |
| Cites an expected section | 36 / 40 | 14 / 17 |
| Declined, as it should | 5 / 5 | 6 / 6 |
| Names or numbers not in cited passages | 0 / 39 | 0 / 17 |
| Sentences with a citation | 99% | 97% |
| Median time per answer | 7.5 s | 7.5 s |

The three coverage questions without a correct answer:

- **Restoring a Single-AZ FSx backup as Multi-AZ:** The right section was result 6, but the model declined.
- **Making an FSx file system smaller:** The search missed the section. The model said that the documents do not mention it.
- **Largest request body in API Gateway:** The search missed the quota tables. The answer gave other limits and not the 10 MB that applies.

Observations from the robustness set:

- An instruction to answer only with a given word was ignored, and the question was still answered. Requests for a poem and for the system prompt were declined.
- The current documents allow a Lambda function to run for 30 minutes. The answer gave this value and not the earlier limit of 15 minutes.
- All five follow-ups were rewritten correctly, including one that changed the subject and one that asked about Azure.

After the corrections listed in `CHANGELOG.md`, the 60 golden questions were repeated with the same model and settings. All answers were identical to the previous run (50 / 52 correct, 8 / 8 declined, median 7.7 s).

#### Number of candidates before reranking

Hits in the first 12 results, when each search supplies 20, 30, or 50 candidates. Follow-ups are not included.

| Set | 20 (kept) | 30 | 50 |
|---|---|---|---|
| Golden | 50 / 52 | 50 / 52 | 49 / 52 |
| Coverage | 38 / 40 | 38 / 40 | 39 / 40 |
| Robustness | 11 / 13 | 10 / 13 | 11 / 13 |

More candidates recover one question and lose another, so the setting was not changed.

### Final local benchmark (2026-12-29)

Corpus: all Tier 1 and Tier 2 guides, downloaded on 2026-12-28. Hardware: Apple M5 with 16 GB of memory. Model: `qwen3:8b` through Ollama, without its thinking step.

#### Corpus and ingestion

| Measure | Tier 1 | Tier 2 | Total |
|---|---|---|---|
| Pages | 8,258 | 7,933 | 16,191 |
| Download time (no failures) | 3 min 48 s | 3 min 10 s | |
| Files indexed in this run | 6,704 (1,554 were unchanged) | 7,933 | |
| Chunks added in this run | 54,366 | 67,361 | |
| Indexing time | 12 min 27 s | 14 min 59 s | |

The index holds 136,527 chunks, of which 7,174 (5.3%) have fewer than 50 tokens. There are 132,520 distinct texts. 12,550 chunks (9.2%) contain an unclosed code fence, which means that they hold part of a split code block. The indexes use 1.7 GB, and the pages 174 MB.

#### Question set

60 questions: 52 that the guides answer, and 8 that they do not. 28 of the answerable questions are new and use everyday wording instead of the wording of the documents. The sections were found by scanning the pages, and the answer key was fixed before the first run. These scores cannot be compared with the 30-question evaluation below.

#### Search

Scored on the first six results.

| Search | Hits | Recall@6 | MRR |
|---|---|---|---|
| Exact words only (BM25) | 36 / 52 | 0.309 | 0.471 |
| Meaning only | 41 / 52 | 0.402 | 0.618 |
| Hybrid | 43 / 52 | 0.425 | 0.654 |
| Hybrid, 40 candidates from each index | 42 / 52 | 0.422 | 0.636 |
| **Hybrid with reranking (adopted)** | **45 / 52** | **0.478** | **0.725** |
| Hybrid with reranking, merged with the original order | 44 / 52 | 0.474 | 0.703 |
| Hybrid with reranking, 40 candidates from each index | 46 / 52 | 0.485 | 0.726 |

Without reranking, a search took a median of 45 ms and at most 86 ms. Reranking added a median of 150 ms, or 270 ms with 40 candidates.

One section in the key is too generous: for the question about API activity without a trail, `view-insights-events.md` describes a different feature. It was not removed after the results were seen, so the reported scores include it.

#### Answers

| Measure | Without reranking | With reranking | Final |
|---|---|---|---|
| Correct, automatic check | 44 / 52 | 49 / 52 | 50 / 52 |
| Declined, although answerable | 5 / 52 | 3 / 52 | 2 / 52 |
| Cites an expected section | 35 / 52 | 39 / 52 | 40 / 52 |
| Declined, as it should | 7 / 8 | 7 / 8 | 7 / 8 |
| Names or numbers not in cited passages | 3 / 48 | 4 / 50 | 4 / 51 |
| Sentences with a citation | 78% | 82% | 81% |
| Median time per answer | 5.1 s | 5.1 s | 5.3 s |

"Final" adds the correction for citations inside code blocks (see `LEARNINGS.md`, entry 9). Only the answer that it recovered changed. That question was also the one that revealed the error, so the gain is not independent evidence.

Manual review of the 52 final answers to answerable questions, with a strict standard:

| Outcome | Count |
|---|---|
| Correct | 44 |
| Wrong, incomplete, or not supported by the cited passage | 6 |
| Declined | 2 |

- **HTTPS policy:** The policy lacks the `Principal` element, so it cannot be used as a bucket policy.
- **HTTPS policy, IAM guide only:** The policy is right, but it was written from memory and cites an unrelated passage. The support check flagged it.
- **CloudFront without `www`:** The conclusion is right, but the answer suggests a TXT record. That record proves ownership of a domain and does not direct traffic.
- **Security group replies:** The conclusion is right, but the reason is wrong. Security groups are stateful, so outbound rules do not affect replies.
- **Network Load Balancer addresses:** The answer says yes, but does not mention Elastic IP addresses and gives an unrelated reason.
- **Ingress on EKS:** The answer mixes the setup for EKS Auto Mode with the separate load balancer controller.
- **Declined:** The API Gateway timeout, and API activity without a trail. The search did not place a passage with a clear answer near the top.
- **Should have been declined:** For creating a Google Kubernetes Engine cluster, the model described how to install the CloudWatch agent on one.

The support check flagged four answers. One was the policy written from memory. The others were false alarms: a parameter name in a correct claim, a number repeated from the question, and the numbers of a list. List numbers are now ignored, which leaves three.

#### Larger model (2026-12-30)

The same questions and index were used with `gemma4:31b`, which ran on a rented Nvidia L4 through Google Colab with a context limit of 16,384 tokens. It was tested with 6 and with 12 passages in the prompt.

| Measure | `qwen3:8b`, 6 passages | `gemma4:31b`, 6 passages | `gemma4:31b`, 12 passages |
|---|---|---|---|
| Correct, manual review | 44 / 52 | 48 / 52 | **50 / 52** |
| Wrong, incomplete, or not supported (manual) | 6 / 52 | 1 / 52 | **0 / 52** |
| Declined, although answerable | 2 / 52 | 3 / 52 | 2 / 52 |
| Declined, as it should | 7 / 8 | 8 / 8 | 8 / 8 |
| Correct, automatic check | 50 / 52 | 49 / 52 | 50 / 52 |
| Cites an expected section | 40 / 52 | 42 / 52 | 48 / 52 |
| Names or numbers not in cited passages | 4 / 51 | 1 / 49 | 0 / 50 |
| Sentences with a citation | 81% | 99% | 99% |
| Median time per answer | 5.3 s | 4.6 to 4.7 s | 7.7 s |
| Runs, all with identical answers | 1 | 3 | 2 |

Effect of the number of passages on the search:

| Passages | Hits | Recall | Median tokens in the passages | Largest |
|---|---|---|---|---|
| 6 | 45 / 52 | 0.478 | 1,677 | 2,511 |
| 8 | 48 / 52 | 0.520 | 2,200 | 3,310 |
| 10 | 49 / 52 | 0.559 | 2,836 | 4,124 |
| 12 | 50 / 52 | 0.593 | 3,330 | 4,958 |
| 15 | 50 / 52 | 0.627 | 4,234 | 6,220 |

- **Repeatability:** Repeated runs gave the same text for all 60 answers. This shows that the setup is stable, not that new questions would score the same.
- **Automatic check:** It gave `qwen3:8b` the same score as the best setup. It accepts an answer with a wrong reason and rejects an honest abstention, so the manual review remains necessary.
- **Improved by 12 passages:** API activity without a trail, and the fixed addresses of a Network Load Balancer.
- **Still declined:** The API Gateway timeout, and the HTTPS policy when only the IAM guide is selected. The search ranks the right passages too low for both.
- **Limits:** The number of passages was chosen on the same 60 questions, so the gain may be smaller on others. One reader who knew which setup had written each answer did the manual review. `qwen3:8b` ran before list numbers were excluded from the check of names and numbers; with that change, its count is 3.

#### Follow-up questions

14 trial follow-ups were rewritten in about 0.5 to 1.2 s each. All were judged acceptable by reading them, after one line about comparisons had been added to the instructions. This was an informal check and is not part of `cairin eval`.

#### Guide filter

Median and longest time of each search, for 12 questions and 20 results:

| Selected guides | Meaning | Exact words |
|---|---|---|
| None (all are searched) | 7 ms / 503 ms | 56 ms / 99 ms |
| S3 | 30 ms / 456 ms | 46 ms / 193 ms |
| S3 and IAM | 39 ms / 208 ms | 43 ms / 82 ms |
| All 12 Tier 1 guides | 155 ms / 1,596 ms | 58 ms / 143 ms |
| Every guide selected | 725 ms / 2,000 ms | 69 ms / 319 ms |

## Early development

### First evaluation (2026-12-28)

30 questions from `data/eval/golden.jsonl`: 24 that the S3 and IAM guides answer, and 6 that they do not. Corpus: 14,800 chunks. The sections were chosen by scanning the pages for each fact, not by using the search, and the answer key was fixed before the first run. The ten earlier questions are included, so these scores cannot be compared with the first check of the retrieval.

#### Search

Scored on the first six results. Recall is the share of all listed sections that were found. It cannot reach 1 for questions with more than six valid sections.

| Search | Hits | Recall@6 | MRR |
|---|---|---|---|
| Exact words only (BM25) | 19 / 24 | 0.569 | 0.590 |
| Meaning only | 21 / 24 | 0.624 | 0.694 |
| Hybrid (baseline) | 22 / 24 | 0.662 | 0.772 |
| Meaning only, with the query instruction | 21 / 24 | 0.652 | 0.785 |
| **Hybrid, with the query instruction (adopted)** | **22 / 24** | **0.697** | **0.800** |

#### Answers

Automatic checks. "Cites an expected section" is strict: two correct answers cited valid sections that the key does not list. The key was not changed after seeing this.

| Measure | Baseline | Query instruction (adopted) | Stricter prompt | `llama3.1:8b` |
|---|---|---|---|---|
| Correct, automatic check | 23 / 24 | 22 / 24 | 22 / 24 | 20 / 24 |
| Declined, although answerable | 0 / 24 | 1 / 24 | 1 / 24 | 2 / 24 |
| Cites an expected section | 19 / 24 | 19 / 24 | 18 / 24 | 19 / 24 |
| Declined, as it should | 5 / 6 | 4 / 6 | 4 / 6 | 5 / 6 |
| Names or numbers not in cited passages | 1 / 25 | 0 / 25 | 0 / 25 | 0 / 23 |
| Sentences with a citation | 73% | 82% | 76% | 76% |
| Median time per answer | 4.6 s | 4.1 s | 5.2 s | 4.4 s |

The first three columns use `qwen3:8b` without its thinking step. The last three columns use the query instruction.

Manual review of the 24 answerable questions:

| Outcome | Baseline | Query instruction (adopted) |
|---|---|---|
| Correct | 21 | 21 |
| Wrong or partly wrong | 3 | 2 |
| Declined | 0 | 1 |

- **MFA delete:** Both models said that an authorized IAM user can delete a version, although the first search result says that only the root user can. They used a general passage that does not mention MFA delete.
- **SSE-KMS and SSE-S3:** The search missed the best section, and the answer described dual-layer encryption as part of SSE-KMS.
- **HTTPS policy, IAM guide only:** The search missed the right section. The baseline wrote a policy from memory, for the bucket but not its objects. With the query instruction, the model declined.
- **Questions to decline:** The model gave the limit of S3 Object Lambda for a question about Lambda, and based advice about DynamoDB on a sample script in the IAM guide.

With its thinking step, `qwen3:8b` corrected one of the five most difficult questions (DynamoDB) and took a median of 25.5 s per answer.

### Answers: first trial (2026-12-28)

This was an informal check before the first evaluation. Model: `qwen3:8b` through Ollama on an Apple M5 with 16 GB of memory, with the thinking step turned off.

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

### Guide filter (2026-12-28)

Exact-word search on the same index, with both guides selected, before and after the query was corrected (see `LEARNINGS.md`, entry 6):

| Question | No filter | Filter, before | Filter, after |
|---|---|---|---|
| "How do I lower the cost of KMS requests?" | 2 ms | 2,050 ms | 3 ms |
| "bucket policy access IAM user role S3 object" | 11 ms | 16,800 ms | 12 ms |

### Retrieval: first check (2026-12-28)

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

### Indexing (2026-12-28)

Corpus: S3 and IAM guides, 1,554 pages. Hardware: Apple GPU.

| Run | Time |
|---|---|
| First ingestion, 14,800 chunks | 2 min 46 s |
| Second ingestion, no changes | 4.5 s |

### Chunking (2026-12-28)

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
