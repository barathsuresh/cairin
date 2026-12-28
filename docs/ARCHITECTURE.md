# Architecture

Cairin has two independent flows. Ingestion prepares documents in advance, and the query flow answers questions from the prepared indexes. This document describes the planned local design; it will be updated as each phase is completed.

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
  -> Hybrid retrieval   top 20 from each index, merged by Reciprocal Rank Fusion; duplicates removed
  -> Prompt             best 6 chunks, numbered as sources
  -> LLM                answer from the sources, or abstain
  -> Citation check     reject unknown numbers; map the rest to file and heading
  -> React chat UI      answer with source cards
```

## Consistency Between the Indexes

Each file is written to Chroma first and to SQLite last. SQLite records which version of each file is complete, including the chunk settings that were used. If ingestion stops partway, the file has no current record, so the next run indexes it again. Changing the chunk settings has the same effect for every file.

The vector store remembers which embedding model created it and refuses to open with another one.

## Boundaries

- The embedder, vector store, and LLM client sit behind small protocols, so the cloud deployment can replace them.
- The code in `src/cairin/` contains no AWS-specific logic. Corpus details belong in `scripts/fetch_data.py`, `data/`, and the documentation.
- The citation check confirms that a cited source exists. It does not prove that the source supports the claim; evaluation covers that.
