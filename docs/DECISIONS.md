# Design Decisions

Short records of the main technical choices, their reasons, and their costs.

## Overview

| # | Decision | Date | Status |
|---|---|---|---|
| 1 | [Chroma as the vector store](#1-chroma-as-the-vector-store) | 2026-12-28 | Accepted |
| 2 | [SQLite FTS5 for lexical search](#2-sqlite-fts5-for-lexical-search) | 2026-12-28 | Accepted |
| 3 | [One OpenAI-compatible LLM client](#3-one-openai-compatible-llm-client) | 2026-12-28 | Accepted |
| 4 | [`bge-small-en-v1.5` embeddings with 450-token chunks](#4-bge-small-en-v15-embeddings-with-450-token-chunks) | 2026-12-28 | Accepted |
| 5 | [Display-only chat history first](#5-display-only-chat-history-first) | 2026-12-28 | Completed in Phase 6 (see decision 11) |
| 6 | [Live AWS documentation as the corpus](#6-live-aws-documentation-as-the-corpus) | 2026-12-28 | Accepted |
| 7 | [Direct HTTP calls to the language model](#7-direct-http-calls-to-the-language-model) | 2026-12-28 | Accepted |
| 8 | [An answer without valid citations is not shown](#8-an-answer-without-valid-citations-is-not-shown) | 2026-12-28 | Accepted |
| 9 | [Keep the prompt and the model after the first evaluation](#9-keep-the-prompt-and-the-model-after-the-first-evaluation) | 2026-12-28 | Accepted |
| 10 | [Local reranking of the search results](#10-local-reranking-of-the-search-results) | 2026-12-29 | Accepted |
| 11 | [Follow-ups are rewritten, and the client keeps the history](#11-follow-ups-are-rewritten-and-the-client-keeps-the-history) | 2026-12-29 | Accepted |
| 12 | [A larger model with 12 passages for the best answers](#12-a-larger-model-with-12-passages-for-the-best-answers) | 2026-12-30 | Accepted |
| 18 | [Compressed reranking model without a GPU](#18-compressed-reranking-model-without-a-gpu) | 2027-01-01 | Accepted |
| 19 | [A silent language model is asked once more](#19-a-silent-language-model-is-asked-once-more) | 2027-01-01 | Accepted |

Decisions 13 to 17 concern the deployment on AWS and are recorded on the `cloud` branch.

## 1. Chroma as the vector store

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Use Chroma in persistent local mode, behind the `VectorStore` protocol.
- **Reason:** It runs inside the Python process, saves to disk, and filters by metadata, so no server is needed.
- **Rejected:** Qdrant. Its local mode is intended for small collections, and the full corpus would probably require running a server.
- **Trade-off:** The cloud deployment may need a different store.

## 2. SQLite FTS5 for lexical search

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Use the BM25 ranking built into SQLite FTS5.
- **Reason:** It is available through the Python standard library, stores its index on disk, and can update the chunks of a single file.
- **Rejected:** `rank-bm25`, which holds the index in memory and must rebuild it after every change.
- **Trade-off:** User queries must be quoted so that punctuation is not read as query syntax.

## 3. One OpenAI-compatible LLM client

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Support any OpenAI-compatible endpoint, configured by base URL, key, and model.
- **Reason:** One adapter covers hosted and local models.
- **Rejected:** A separate adapter for each provider.
- **Trade-off:** Features specific to one provider are not available.

## 4. `bge-small-en-v1.5` embeddings with 450-token chunks

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Embed locally with `BAAI/bge-small-en-v1.5`. Limit chunks to 450 tokens, including the heading breadcrumb, with an overlap of 60.
- **Reason:** The model is free, runs on a laptop, and is quick to re-index. It ignores input beyond 512 tokens, so larger chunks would lose text without warning.
- **Rejected:** Larger local models, until evaluation shows that they are needed, and paid embedding APIs.
- **Trade-off:** Larger models may retrieve more accurately. Changing the model requires a full re-index.

## 5. Display-only chat history first

**Date:** 2026-12-28 | **Status:** Completed in Phase 6 (see decision 11)

- **Decision:** Phase 4 displays earlier messages but treats each question independently. Phase 6 adds follow-up questions by rewriting them as standalone questions.
- **Reason:** Basic retrieval should be measured before another LLM step is added.
- **Trade-off:** Until Phase 6, questions that depend on earlier messages will retrieve poorly.

## 6. Live AWS documentation as the corpus

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Download the current guides from `docs.aws.amazon.com` as Markdown. Keep the downloaded copy until it is refreshed explicitly.
- **Reason:** The content is current, covers every planned service, and needs no HTML or AsciiDoc parser.
- **Rejected:** The `awsdocs` GitHub repositories. Most are empty, and their last useful commits date from 2023 (see `LEARNINGS.md`, entry 1).
- **Trade-off:** The live content changes, so a refresh can affect evaluation scores. The site terms must be reviewed before any public deployment.

## 7. Direct HTTP calls to the language model

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Call the chat endpoint with `httpx`. An optional `CAIRIN_LLM_REASONING_EFFORT` setting controls the thinking step of models that have one, and is not sent when empty.
- **Reason:** Cairin uses a single endpoint, and `httpx` was already installed through Chroma.
- **Rejected:** The `openai` package, which adds a dependency for one request.
- **Trade-off:** Features such as automatic retries would have to be added if they are needed.

## 8. An answer without valid citations is not shown

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Remove citation numbers that do not exist. If none remain, return the abstention message instead of the reply.
- **Reason:** Every answer must be traceable to the documents.
- **Rejected:** Showing the reply with a warning, which would still present an unsupported answer.
- **Trade-off:** A correct answer is lost when the model forgets to cite it.

## 9. Keep the prompt and the model after the first evaluation

**Date:** 2026-12-28 | **Status:** Accepted

- **Decision:** Keep the current prompt and `qwen3:8b` without its thinking step for development. Adopt the query instruction.
- **Reason:** The query instruction improved the search at no cost. A stricter prompt improved one answer, which is too little evidence, and was about one second slower. Thinking corrected one of five difficult questions and took about 25 seconds per answer. `llama3.1:8b` scored lower.
- **Rejected:** Retrieving 40 candidates from each index. It recovered one question that was lost again with 60, so the gain is not reliable.
- **Trade-off:** The known wrong answers remain until the search or the model is improved.

## 10. Local reranking of the search results

**Date:** 2026-12-29 | **Status:** Accepted

- **Decision:** Score all candidates of the hybrid search with `cross-encoder/ms-marco-MiniLM-L6-v2`, and keep the best six. An empty `CAIRIN_RERANK_MODEL` turns this off.
- **Reason:** On the full corpus it raised the MRR from 0.654 to 0.725 and the automatic answer score from 44 to 49 of 52, for about 150 ms per search. It runs locally and needs no new dependency.
- **Rejected:** `BAAI/bge-reranker-base`, which was no better on the smaller corpus and took about one second. Retrieving 40 candidates from each index, which found one more question but took 270 ms. Merging the reranked order with the original one, which scored lower.
- **Trade-off:** Some questions become worse. Without reranking, the question about the API Gateway timeout received an answer; with it, the model declined.

## 11. Follow-ups are rewritten, and the client keeps the history

**Date:** 2026-12-29 | **Status:** Accepted

- **Decision:** The LLM rewrites a follow-up as a standalone question before the search. The chat UI sends the last three answered exchanges with each question.
- **Reason:** The search needs a complete question. A stateless backend needs no storage, sessions, or cleanup.
- **Rejected:** Adding the conversation to the answer prompt, which would not improve the search and would use the limited context.
- **Trade-off:** Each follow-up takes about one more second, and a wrong rewrite leads to a wrong search. The chat UI therefore displays the rewritten question.

## 12. A larger model with 12 passages for the best answers

**Date:** 2026-12-30 | **Status:** Accepted

- **Decision:** Use a model of the quality of `gemma4:31b` with `CAIRIN_FINAL_TOP_K=12` when a GPU or a hosted model is available. Keep `qwen3:8b` with 6 passages as the default for a laptop.
- **Reason:** Manual review found 50 of 52 answers correct and none wrong, compared with 44 correct and 6 wrong for the default. Repeated runs gave identical answers.
- **Rejected:** 12 passages as the default. They can hold 4,958 tokens, which exceeds the 4,096-token context of the local setup. 15 passages found no additional section.
- **Trade-off:** An answer takes a median of 7.7 s instead of 4.6 s with 6 passages, and the larger model does not fit on a laptop with 16 GB of memory.

## 18. Compressed reranking model without a GPU

**Date:** 2027-01-01 | **Status:** Accepted

- **Decision:** Without a GPU, run the 8-bit version of the reranking model with ONNX Runtime, and score several passages at once. With a GPU, keep the full model. The choice is automatic. A model that offers no compressed version is used in full.
- **Reason:** In a container with 4 processors, reranking took 0.27 s instead of 1.20 s. The same number of correct sections was found, and 105 of 109 answers remained correct.
- **Rejected:** The compressed version on every computer. On an Apple GPU, the full model is faster (0.12 s instead of 0.21 s) and found one section more.
- **Trade-off:** The order of the results can differ slightly between computers with and without a GPU. `onnxruntime`, `numpy`, and `huggingface-hub` are now direct dependencies, but other packages already required them.

## 19. A silent language model is asked once more

**Date:** 2027-01-01 | **Status:** Accepted

- **Decision:** If the setting `CAIRIN_LLM_RETRY_AFTER` is above zero and the model sends nothing for that many seconds, the request is stopped and sent once more. The default is zero: wait up to 180 s, and do not repeat.
- **Reason:** A hosted model (Gemma 4 31B on Amazon Bedrock) sometimes stayed silent for minutes, although half of its replies took 0.7 s or less. With a limit of 15 s, 1 of 2,849 questions failed in a load test, instead of 16 of 2,791.
- **Rejected:** The same limit for every model. A local model can need longer than 15 s for a normal answer, especially when it must first be loaded. More than one repetition, because the user would wait even longer.
- **Trade-off:** A normal reply that takes longer than the limit is also stopped and requested again, which costs time and is paid for twice.
