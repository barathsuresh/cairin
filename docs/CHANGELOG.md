# Changelog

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
