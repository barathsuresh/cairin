<div align="center">
  <img src="docs/assets/icon.svg" alt="Cairin icon" width="96" height="96">
  <h1>Cairin</h1>
  <p><strong>Answers from your documents, with a source for each claim</strong></p>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.11 to 3.14" src="https://img.shields.io/badge/python-3.11%20to%203.14-blue.svg">
  <img alt="React 19" src="https://img.shields.io/badge/react-19-blue.svg">
  <img alt="Deployment: AWS with Terraform" src="https://img.shields.io/badge/deployment-AWS%20%2B%20Terraform-blue.svg">
  <br><br>
  <a href="#quick-start">Quick start</a> ·
  <a href="#results">Results</a> ·
  <a href="#deployment">Deployment</a> ·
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
- [Deployment](#deployment)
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
- **Deployment on AWS:** Terraform creates an application that adds and removes servers automatically, and removes it again after use.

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

| Measure | Result |
|---|---|
| Correct answers, automatic check | 105 of 109, both with the local index and on AWS |
| Questions declined, as they should be | 19 of 19, both with the local index and on AWS |
| Typical answer on AWS, one person | 1.6 to 2.5 s |
| Typical answer on AWS, 20 people at the same time | 16 s with one server, 2.7 s with eight |

These results use Gemma 4 31B on Amazon Bedrock and 12 passages for each question. A smaller model on a laptop is less accurate: in a stricter review, `qwen3:8b` answered 44 of 52 questions correctly.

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
| `uv run cairin publish` | Copy the local index to PostgreSQL. |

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

## Deployment

### Container

The image contains the backend and the search models, but not the index. The index must be copied to `/tmp`, because Chroma needs to write to it.

```bash
docker build -t cairin-api .
docker run --rm -p 127.0.0.1:8000:8000 --env-file <settings file> -v "$PWD/data/indexes:/index:ro" \
  cairin-api sh -c "cp -r /index /tmp/indexes && exec cairin serve --host 0.0.0.0"
```

The API has no login, so publish the port only on this computer. The settings file must not set `CAIRIN_INDEX_DIR`, and must not contain comments after values. A language model on the same computer is reached through `host.docker.internal` instead of `localhost`.

### PostgreSQL

Several servers can share one index in PostgreSQL with the pgvector extension. Documents are still indexed locally, and then copied to the database:

```bash
docker run -d --name cairin-postgres -p 127.0.0.1:5433:5432 -e POSTGRES_PASSWORD=local -e POSTGRES_DB=cairin --shm-size 1g pgvector/pgvector:pg17
uv sync --extra aws
export CAIRIN_DATABASE_URL=postgresql://postgres:local@localhost:5433/cairin
uv run cairin publish                             # Replace the index in the database
uv run cairin serve                               # Searches now use the database
uv run python scripts/load_test.py http://localhost:8000
```

### AWS

Terraform creates the application for a period of use and removes it afterwards. The requirements are Docker, Terraform, and the AWS CLI. Write `alert_email = "<address>"` to `infra/terraform.tfvars`, which git ignores, and sign in with `aws login`.

```bash
make build    # After changes to the code: build the image and the chat page
make dump     # After changes to the documents: copy the index to data/cairin.dump
make up       # Create the application; prints its address
make down     # Remove everything except the cost alerts
```

Run `make build` and `make dump` once before the first `make up`. `make dump` uses the `cairin-postgres` container from the previous section. Terraform shows its plan and asks before it changes anything; always read the plan.

> [!WARNING]
> The application costs about 0.26 US dollars an hour with one server and 1.41 with eight (list prices, January 2027), plus the language model. The servers stop after four hours, but the database and the load balancer are billed until `make down`. There is no login: everyone who knows the address can use the application while it exists.

## Project structure

```text
src/cairin/     Backend: ingestion, search, answers, evaluation, API, and command line
frontend/       Chat interface (React, TypeScript, Vite)
scripts/        Download of the AWS guides and load test
data/eval/      Evaluation questions
tests/          Unit tests, which need no network and no model
docs/           Architecture, decisions, results, and known issues
infra/          Terraform files for AWS
Dockerfile      Backend image
Makefile        Commands for the deployment on AWS
```

## Development

```bash
uv run ruff check . && uv run pytest
cd frontend && npm test && npm run build
```

The tests for PostgreSQL run only if `CAIRIN_TEST_DATABASE_URL` names an empty database, because they replace its tables.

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
