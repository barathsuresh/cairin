# Changelog

## Higher Scaling Target (2027-01-01, `cloud`)

- AWS now adds servers above 30 questions a minute for each server instead of 15. This has not been tested on AWS yet (`KNOWN_ISSUES.md`, issue 36).

## Track B, Step 7: Second Test on AWS (2027-01-01, `cloud`)

- Created and removed the application with `make up` and `make down` for the first time.
- Tested the faster reranking and the second request to a silent model with one to eight servers (see `RESULTS.md`).
- Observed that AWS removes servers when the load ends.

## Second Request to a Silent Model (2027-01-01, `dev`, `cloud`)

- Added the setting `CAIRIN_LLM_RETRY_AFTER`: a language model that stays silent for this many seconds is asked once more. It is off by default, and set to 15 seconds on AWS (decision 19).

## Time of Each Step in the Log (2027-01-01, `dev`, `cloud`)

- `cairin serve` now logs how long each question takes: rewriting, waiting for the search, both indexes, reranking, and the language model. The question itself is not logged.

## Faster Reranking without a GPU (2027-01-01, `dev`, `cloud`)

- Added the compressed version of the reranking model, which is used when the computer has no GPU.

## Documentation and License (2027-01-01, `cloud`)

- Added the MIT License and the third-party notices.
- Rewrote the README, and added an overview of the documentation.
- Arranged the results and the known issues by topic, with summaries at the top.
- Added the deployment on AWS to the architecture.

## Track B, Step 6: Application on AWS and Load Tests (2027-01-01, `cloud`)

- Deployed the application on AWS with Terraform. All 128 questions gave the same result as on the development computer.
- Measured simultaneous questions and automatic scaling with one to eight servers, and the failure of one server (see `RESULTS.md`).
- Removed the application and its stored files from AWS. Only the budget remains.
- Tested a compressed reranking model locally.
- Added a `Makefile` to build, create, and remove the application.

## Track B, Step 5: Search in PostgreSQL (2027-01-01, `cloud`)

- Added the search in PostgreSQL and the command `cairin publish`. The quality equals that of the local index, apart from one question that should have been declined (see `RESULTS.md`).
- Added `scripts/load_test.py`, which measures answers for several people at the same time.

## Track B, Step 4: Backend on AWS Lambda (2026-12-31, `cloud`)

- Deployed the backend as a private Lambda function that copies the index from S3 when it starts. It needs no stored key for Amazon Bedrock.
- Measured the first answers on AWS. They are correct but slower than planned (see `RESULTS.md` and `KNOWN_ISSUES.md`).
- Removed the Lambda deployment on 2027-01-01, and selected EC2 with PostgreSQL instead (decision 16).

## Track B, Step 3: Model on Amazon Bedrock (2026-12-31, `cloud`)

- Ran all 128 evaluation questions with Gemma 4 31B on Amazon Bedrock. The quality equals that of the same model on Colab, and the answers are much faster. No change in the code was needed.

## Track B, Step 2: Cost Alerts (2026-12-30, `cloud`)

- Added the first Terraform files, and created a monthly budget of 5 US dollars for Cairin with email alerts.
- Activated the `project` tag for cost reports, so that the costs of the two projects in the account can be separated.

## Track B, Step 1: Container (2026-12-30, `cloud`)

- Added a container image of the backend, and tested it with limits similar to AWS Lambda.
- Added the `--host` option to `cairin serve`. The default still accepts connections only from the same computer.
- PyTorch on Linux no longer installs GPU libraries.
- Selected Terraform for the AWS infrastructure.
- Reduced the search time in the container from 3.1 s to 1.2 s, by scoring passages one at a time without a GPU and by limiting the threads.

## Hardening after Phase 6 (2026-12-30, `dev`)

- Added 68 evaluation questions in two sets: `coverage.jsonl` for guides with few or no questions, and `robustness.jsonl` for untidy wording, false assumptions, manipulation, and follow-ups.
- `cairin eval` now scores follow-up questions.
- Extended the unit tests to the command line, the wrappers of the search models, simultaneous requests, and the path from a file on disk to an API answer.
- Corrected incomplete results when several requests read the exact-word index at once.
- Corrected the loss of answers with citations such as `[1-3]` or `[Source 1]`, and abstentions that were counted as answers because they had a citation.
- Unusual model replies, invalid characters in a question, and failures of the search no longer cause an unexplained error.

## Phase 6: Full Corpus, Follow-ups, and Reranking (2026-12-29, `dev`)

- Indexed all Tier 1 and Tier 2 guides (16,191 pages, 136,527 chunks).
- Extended the question set to 60 questions and recorded the final local benchmark.
- Added local reranking of the search results, after the evaluation showed that it helps.
- Added follow-up questions, which are rewritten as standalone questions before the search.
- Added a warning for names and numbers that the cited passages do not contain, and a "New chat" button.
- Corrected the loss of answers whose only citation was inside a code block.
- Compared `gemma4:31b` with the local model, and confirmed that repeated runs give identical answers (2026-12-30).

## Phase 5: Evaluation (2026-12-28, `dev`)

- Added the `cairin eval` command, which scores the search and the answers.
- Extended the question set from 10 to 30, including six questions that the documents cannot answer.
- Recorded the first baseline, and compared search variants, prompts, and models.
- Adopted the query instruction recommended for the embedding model.
- Replies that contain only citation numbers are now treated as abstentions.

## Phase 4: Answers, API, and Chat UI (2026-12-28, `dev`)

- Added a client for OpenAI-compatible language models, tested locally with Ollama and `qwen3:8b`.
- Added cited answers with a citation check, and abstention when no valid citation remains.
- Added the `/health` and `/query` endpoints, and the `cairin serve` command. `cairin query` now returns answers.
- Added a guide filter to both searches.
- Added the React chat UI with a source panel beside the conversation, guide filters, and error messages.

## Phase 3: Indexing and Hybrid Search (2026-12-28, `dev`)

- Added local embeddings, the Chroma vector store, and the SQLite FTS5 index.
- Added incremental ingestion, which replaces changed files and removes deleted ones.
- Added hybrid search with Reciprocal Rank Fusion and removal of duplicate text.
- Added the `cairin ingest` and `cairin query --retrieval-only` commands.
- Wrote the first ten evaluation questions and recorded the first retrieval scores.

## Phase 2: Parsing and Chunking (2026-12-28, `dev`)

- Added the document loader, the Markdown parser, and the heading-aware splitter, with offline tests.
- Measured the chunks produced from the S3 and IAM guides (see `RESULTS.md`).
- Moved development to the `dev` branch.

## Phase 1: Project Setup and Data Download (2026-12-28, `main`)

- Added the Python package, with validated settings and shared data models.
- Downloaded the S3 and IAM guides (1,554 pages) as the first development corpus.
- Added the README.

## Phase 0: Documentation and Repository Hygiene (2026-12-28, `main`)

- Added the project documentation in `docs/`, `.gitignore`, and `.env.example`.
- Added `scripts/fetch_data.py`, which downloads the current AWS guides as Markdown, with offline tests.
- Recorded the initial design decisions.
