# Architecture

Cairin has two independent flows. Ingestion prepares documents in advance, and the query flow answers questions from the prepared indexes. This document describes the local design; it is updated as each phase is completed.

## Ingestion

```text
data/raw/<tier>/<source>
  -> Loader       read Markdown files and hash each one
  -> Hash check   skip unchanged files; delete chunks of changed or removed files
  -> Parser       extract text and the heading hierarchy; drop link lists and dividers
  -> Splitter     create chunks of up to 450 tokens that never cross a heading
  -> Embedder     convert each chunk to a vector
  -> Indexes      Chroma (meaning) and SQLite FTS5 (exact words)
```

## Query

```text
React chat UI
  -> POST /query
  -> Guide filter       optional; applied inside both searches, before their result limits
  -> Hybrid retrieval   top 20 from each index, merged by Reciprocal Rank Fusion; duplicates removed
  -> Prompt             best 6 chunks, numbered as sources
  -> LLM                answer from the sources, or abstain
  -> Citation check     remove unknown numbers; renumber the rest in order of appearance
  -> React chat UI      answer with source cards
```

## Consistency Between the Indexes

Each file is written to Chroma first and to SQLite last. SQLite records which version of each file is complete, including the chunk settings that were used. If ingestion stops partway, the file has no current record, so the next run indexes it again. Changing the chunk settings has the same effect for every file.

The vector store remembers which embedding model created it and refuses to open with another one.

## Answers and Citations

The model sees numbered passages without file paths, so it cannot invent a path. In the checked answer, `[n]` always refers to the nth source in the response. If no valid citation remains, the reply is replaced by the abstention message. If the model fails or stops early, the API returns HTTP 502 with a message that is safe to display.

The API runs requests in several threads. Searches take turns, because they share the embedding model and the database connection. Calls to the language model can overlap.

The chat UI keeps the conversation in memory only. It does not render HTML or load images from answers and passages.

## Evaluation

Each question lists every section that answers it, a pattern that a correct answer must contain, and an optional guide filter. Sections are used instead of chunk IDs, so the questions remain valid when the chunk settings change. `cairin eval` uses the same search, prompt, and citation check as the API.

The automatic checks can miss a wrong answer. The command therefore prints every answer for review.

## Boundaries

- The embedder, vector store, and LLM client sit behind small protocols, so the cloud deployment can replace them.
- The code in `src/cairin/` contains no AWS-specific logic. Corpus details belong in `scripts/fetch_data.py`, `data/`, and the documentation.
- The citation check confirms that a cited source exists. It does not prove that the source supports the claim; evaluation covers that.
