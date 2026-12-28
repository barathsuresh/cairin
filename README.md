# Cairin

Cairin answers technical questions from a collection of documents and cites the source of each claim. When the documents do not contain the answer, it is designed to say so rather than guess.

The engine works with any document collection. The first one is the current AWS documentation, selected to match the AWS Certified Solutions Architect – Associate (SAA-C03) syllabus.

## Status

Cairin is under development. Documents can be downloaded, indexed, and searched from the command line. Generated answers and the chat interface are not available yet. See the [changelog](docs/CHANGELOG.md) for progress.

## Setup

Cairin requires Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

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

## Development

```bash
uv run ruff check . && uv run pytest
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md): how the system is designed
- [Design decisions](docs/DECISIONS.md): what was chosen, and why
- [Results](docs/RESULTS.md): measured evaluation scores
- [Learnings](docs/LEARNINGS.md): problems encountered and their solutions
- [Known issues](docs/KNOWN_ISSUES.md): current limitations and planned actions
- [Changelog](docs/CHANGELOG.md): completed work by phase
