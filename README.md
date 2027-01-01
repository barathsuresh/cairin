# Cairin

Cairin answers technical questions from a collection of documents and cites the source of each claim. When the documents do not contain the answer, it is designed to say so rather than guess.

The engine works with any document collection. The first one is the current AWS documentation, selected to match the AWS Certified Solutions Architect – Associate (SAA-C03) syllabus.

## Status

Cairin is under development. Documents can be indexed, and questions can be answered from the command line or in a local chat interface. In the latest evaluation, most but not all answers were correct (see the [results](docs/RESULTS.md)), so check the cited passages. See the [changelog](docs/CHANGELOG.md) for progress.

## Setup

Cairin requires Python 3.11 to 3.14, [uv](https://docs.astral.sh/uv/), and Node.js 22.18 or later for the chat interface.

```bash
uv sync                                            # Install dependencies
cp .env.example .env                               # Create a local configuration
uv run python scripts/fetch_data.py tier1 s3 iam   # Download two AWS guides to start
```

Then index the documents and search them:

```bash
uv run cairin ingest --tier tier1
uv run cairin query "How many parts can an S3 multipart upload have?" --retrieval-only
```

The first ingestion also downloads the embedding model, and the first search downloads the reranking model. Later ingestion runs process only new, changed, and deleted files.

To download every guide in a tier, omit the guide names. The full Tier 1 and Tier 2 corpus has about 16,200 pages; indexing it took about half an hour on an Apple M5 and uses 1.7 GB of disk space. Add `--refresh` to replace existing pages with their latest versions. Downloaded documentation belongs to AWS and is not part of this repository.

## Answers

Cairin works with any OpenAI-compatible language model. For a local model, install [Ollama](https://ollama.com), run `ollama pull qwen3:8b`, and set these values in `.env`:

```env
CAIRIN_LLM_BASE_URL=http://localhost:11434/v1
CAIRIN_LLM_MODEL=qwen3:8b
CAIRIN_LLM_REASONING_EFFORT=none
```

With a hosted model, the question, the recent conversation, and the retrieved passages are sent to its provider.

Ask from the command line, or start the backend and the chat interface in two terminals:

```bash
uv run cairin query "How many parts can an S3 multipart upload have?"

uv run cairin serve                            # Backend, http://localhost:8000
cd frontend && npm install && npm run dev      # Chat interface, http://localhost:5173
```

The chat interface understands follow-up questions and shows the question that it searched for. A warning appears when an answer contains a name or number that its cited passages do not.

Restart the backend after ingesting documents.

## Evaluation

```bash
uv run cairin eval                     # Score the search and the answers
uv run cairin eval --retrieval-only    # Score the search only
```

The default questions are in `data/eval/golden.jsonl`. Select another set with `--dataset`: `data/eval/coverage.jsonl` covers the remaining guides, and `data/eval/robustness.jsonl` contains untidy, misleading, and follow-up questions. All sets require the Tier 1 and Tier 2 guides.

## Development

```bash
uv run ruff check . && uv run pytest
cd frontend && npm test && npm run build
```

## Container

The image contains the backend and the search models. The index must be copied to `/tmp`, because Chroma needs to write to it. The API has no login, so publish the port only on this computer. A local language model is reached through `host.docker.internal` instead of `localhost`.

```bash
docker build -t cairin-api .
docker run --rm -p 127.0.0.1:8000:8000 --env-file <settings file> -v "$PWD/data/indexes:/index:ro" \
  cairin-api sh -c "cp -r /index /tmp/indexes && exec cairin serve --host 0.0.0.0"
```

The settings file must not set `CAIRIN_INDEX_DIR`, and must not contain comments after values.

## PostgreSQL

Several servers can share one index in PostgreSQL with the pgvector extension. Documents are still indexed locally, and then copied to the database:

```bash
docker run -d --name cairin-postgres -p 127.0.0.1:5433:5432 -e POSTGRES_PASSWORD=local -e POSTGRES_DB=cairin --shm-size 1g pgvector/pgvector:pg17
uv sync --extra aws
export CAIRIN_DATABASE_URL=postgresql://postgres:local@localhost:5433/cairin
uv run cairin publish                             # Replace the index in the database
uv run cairin serve                               # Searches now use the database
uv run python scripts/load_test.py http://localhost:8000
```

The tests for PostgreSQL run only if `CAIRIN_TEST_DATABASE_URL` names an empty database, because they replace its tables.

## AWS

The Terraform files are in `infra/`. Write `alert_email = "<address>"` to `infra/terraform.tfvars`, which git ignores, and sign in with `aws login`. Always read the plan before applying it.

`infra/` holds what stays: the cost alerts, the container image, and a copy of the index. `infra/app/` holds the running application, which is billed by the hour. Create it to use Cairin, and destroy it afterwards.

```bash
# Once, and after changes to the code or the documents
docker exec cairin-postgres pg_dump -U postgres -d cairin -Fc --no-owner --no-acl > data/cairin.dump
terraform -chdir=infra init && terraform -chdir=infra apply
docker build --provenance=false -t cairin-api .   # Push it to the repository that Terraform prints
(cd frontend && npm ci && VITE_API_BASE_URL=. npm run build)

# infra/app/terraform.tfvars, which git ignores:
#   image_digest = "sha256:<digest of the pushed image>"

terraform -chdir=infra/app init
terraform -chdir=infra/app apply                  # Create the application; prints its address
terraform -chdir=infra/app destroy                # Remove it
```

There is no login: everyone who knows the address can use Cairin while it exists, and each answer costs money. The servers stop after four hours, but the database and the load balancer are billed until `destroy`.

## Documentation

- [Architecture](docs/ARCHITECTURE.md): how the system is designed
- [Design decisions](docs/DECISIONS.md): what was chosen, and why
- [Results](docs/RESULTS.md): measured evaluation scores
- [Learnings](docs/LEARNINGS.md): problems encountered and their solutions
- [Known issues](docs/KNOWN_ISSUES.md): current limitations and planned actions
- [Changelog](docs/CHANGELOG.md): completed work by phase
