# Cairin

Cairin answers technical questions from a collection of documents and cites the source of each claim. When the documents do not contain the answer, it is designed to say so rather than guess.

The engine works with any document collection. The first one is the current AWS documentation, selected to match the AWS Certified Solutions Architect – Associate (SAA-C03) syllabus.

## Status

Cairin is under development. Documents can be indexed, and questions can be answered from the command line or in a local chat interface. In the first evaluation, most but not all answers were correct (see the [results](docs/RESULTS.md)), so check the cited passages. See the [changelog](docs/CHANGELOG.md) for progress.

## Setup

Cairin requires Python 3.11 or later, [uv](https://docs.astral.sh/uv/), and Node.js 22.18 or later for the chat interface.

```bash
uv sync                                            # Install dependencies
cp .env.example .env                               # Create a local configuration
uv run python scripts/fetch_data.py tier1 s3 iam   # Download two AWS guides
```

Then index the documents and search them:

```bash
uv run cairin ingest --tier tier1
uv run cairin query "How many parts can an S3 multipart upload have?" --retrieval-only
```

The first ingestion also downloads the embedding model. Later runs process only new, changed, and deleted files.

To download every guide in a tier, omit the guide names. Add `--refresh` to replace existing pages with their latest versions. Downloaded documentation belongs to AWS and is not part of this repository.

## Answers

Cairin works with any OpenAI-compatible language model. For a local model, install [Ollama](https://ollama.com), run `ollama pull qwen3:8b`, and set these values in `.env`:

```env
CAIRIN_LLM_BASE_URL=http://localhost:11434/v1
CAIRIN_LLM_MODEL=qwen3:8b
CAIRIN_LLM_REASONING_EFFORT=none
```

With a hosted model, the question and the retrieved passages are sent to its provider.

Ask from the command line, or start the backend and the chat interface in two terminals:

```bash
uv run cairin query "How many parts can an S3 multipart upload have?"

uv run cairin serve                            # Backend, http://localhost:8000
cd frontend && npm install && npm run dev      # Chat interface, http://localhost:5173
```

Restart the backend after ingesting documents.

## Evaluation

```bash
uv run cairin eval                     # Score the search and the answers
uv run cairin eval --retrieval-only    # Score the search only
```

The questions are in `data/eval/golden.jsonl`. They require the S3 and IAM guides.

## Development

```bash
uv run ruff check . && uv run pytest
cd frontend && npm test && npm run build
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md): how the system is designed
- [Design decisions](docs/DECISIONS.md): what was chosen, and why
- [Results](docs/RESULTS.md): measured evaluation scores
- [Learnings](docs/LEARNINGS.md): problems encountered and their solutions
- [Known issues](docs/KNOWN_ISSUES.md): current limitations and planned actions
- [Changelog](docs/CHANGELOG.md): completed work by phase
