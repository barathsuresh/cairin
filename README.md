<div align="center">
  <img src="docs/assets/icon.svg" alt="Cairin icon" width="96" height="96">
  <h1>Cairin</h1>
  <p><strong>Answers from your documents, with a source for each claim</strong></p>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.11 to 3.14" src="https://img.shields.io/badge/python-3.11%20to%203.14-blue.svg">
  <img alt="React 19" src="https://img.shields.io/badge/react-19-blue.svg">
  <br><br>
  <a href="#quick-start">Quick start</a> ·
  <a href="#results">Results</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="#license">License</a>
</div>

Cairin answers technical questions from a collection of documents and cites the source of each claim. When the documents do not contain the answer, it is designed to say so rather than guess.

The engine works with any collection of Markdown documents. The first one is the current AWS documentation: 33 guides with about 16,200 pages, selected to match the AWS Certified Solutions Architect – Associate (SAA-C03) syllabus.

> [!NOTE]
> Most, but not all, answers are correct. Check the cited passages before you rely on an answer. Cairin is an independent project and is not affiliated with Amazon Web Services.

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Results](#results)
- [Quick start](#quick-start)
- [Usage](#usage)
- [Project structure](#project-structure)
- [Development](#development)
- [Documentation](#documentation)
- [License](#license)

## Features

- **Cited answers:** Every answer links to the passages that it uses. A reply without a valid citation is not shown.
- **Hybrid search:** Search by meaning and search by exact words are combined, and a second model sorts the results.
- **Support check:** A warning names any number or technical name in an answer that the cited passages do not contain.
- **Follow-up questions:** A question such as "And what is the maximum?" is rewritten as a complete question before the search.
- **Incremental indexing:** Only new, changed, and deleted files are processed again.
- **Free choice of model:** Any OpenAI-compatible language model works, on your computer or hosted.
- **Measured quality:** 128 questions test the search, the answers, and the ability to decline.

## How it works

```mermaid
flowchart TB
    subgraph Ingestion
        D[Markdown documents] --> C[Chunks with headings] --> I[(Search index)]
    end
    subgraph Query
        Q[Question] --> H[Search by meaning<br/>and by exact words] --> R[Reranking] --> L[Language model] --> V[Citation check] --> A[Answer with sources]
    end
    I --> H
```

[Architecture](docs/ARCHITECTURE.md) describes each step.

## Results

Every set was written before its first run. 109 questions can be answered from the documents, and 19 cannot and should be declined.

| Model | Passages | Correct answers | Declined, as it should |
|---|---|---|---|
| `gemma4:31b` on a rented GPU | 12 | 104 of 109 | 19 of 19 |
| `qwen3:8b` on a laptop with 16 GB (first set only) | 6 | 44 of 52 | 7 of 8 |

See [Results](docs/RESULTS.md) for the methods, all measurements, and their limits.

## Quick start

Cairin requires Python 3.11 to 3.14, [uv](https://docs.astral.sh/uv/), and Node.js 22.18 or later for the chat interface.

**1. Install Cairin and download two guides to start.**

```bash
uv sync
cp .env.example .env
uv run python scripts/fetch_data.py tier1 s3 iam
```

**2. Index the documents and try the search.** The first run also downloads the two search models.

```bash
uv run cairin ingest --tier tier1
uv run cairin query "How many parts can an S3 multipart upload have?" --retrieval-only
```

**3. Select a language model.** For a local model, install [Ollama](https://ollama.com), run `ollama pull qwen3:8b`, and set these values in `.env`:

```env
CAIRIN_LLM_BASE_URL=http://localhost:11434/v1
CAIRIN_LLM_MODEL=qwen3:8b
CAIRIN_LLM_REASONING_EFFORT=none
```

**4. Start the backend and the chat interface** in two terminals, and open http://localhost:5173.

```bash
uv run cairin serve
cd frontend && npm install && npm run dev
```

## Usage

### Commands

| Command | Purpose |
|---|---|
| `uv run python scripts/fetch_data.py tier1` | Download every guide of a tier. Add `--refresh` to replace existing pages. |
| `uv run cairin ingest --tier tier1` | Index new and changed documents. |
| `uv run cairin query "<question>"` | Answer a question. Add `--retrieval-only` to show only the passages. |
| `uv run cairin serve` | Start the backend at http://localhost:8000. |
| `uv run cairin eval` | Score the search and the answers. Add `--retrieval-only` to score only the search. |

Restart the backend after ingesting documents. Indexing all Tier 1 and Tier 2 guides took about half an hour on an Apple M5 and uses 1.7 GB of disk space.

### Configuration

All settings are environment variables or lines in `.env`. [`.env.example`](.env.example) explains each one. Use `CAIRIN_FINAL_TOP_K=12` for better answers if the model has a context limit of at least 16,384 tokens.

With a hosted model, the question, the recent conversation, and the retrieved passages are sent to its provider.

### Evaluation

`cairin eval` uses `data/eval/golden.jsonl`. Select another set with `--dataset`. All sets require the Tier 1 and Tier 2 guides.

| Set | Questions | Content |
|---|---|---|
| `golden.jsonl` | 60 | Main set |
| `coverage.jsonl` | 45 | Guides that the main set barely covers |
| `robustness.jsonl` | 23 | Untidy, misleading, manipulative, and follow-up questions |

## Project structure

```text
src/cairin/     Backend: ingestion, search, answers, evaluation, API, and command line
frontend/       Chat interface (React, TypeScript, Vite)
scripts/        Download of the AWS guides
data/eval/      Evaluation questions
tests/          Unit tests, which need no network and no model
docs/           Architecture, decisions, results, and known issues
```

## Development

```bash
uv run ruff check . && uv run pytest
cd frontend && npm test && npm run build
```

| Branch | Content |
|---|---|
| `dev` | Development of the local application |
| `main` | Reviewed local application |
| `cloud` | `main` with the deployment on AWS |

## Documentation

The [documentation overview](docs/README.md) lists all documents. Start with [Architecture](docs/ARCHITECTURE.md), [Results](docs/RESULTS.md), and [Known issues](docs/KNOWN_ISSUES.md).

## License

Cairin is available under the [MIT License](LICENSE). Libraries, models, and fonts from others keep their own licenses, which are listed in the [third-party notices](THIRD_PARTY_NOTICES.md).

The AWS documentation belongs to Amazon Web Services. It is not part of this repository and is not covered by the license. `scripts/fetch_data.py` downloads it to your computer, and the [AWS site terms](https://aws.amazon.com/terms/) apply to its use.
