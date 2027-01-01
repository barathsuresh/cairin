# CLAUDE.md — Cairin

## 1. Project Overview

**Cairin** is a domain-agnostic Retrieval-Augmented Generation (RAG) engine designed to answer technical questions with **grounded, citation-backed responses** over any document corpus.

- **Initial corpus:** Current AWS documentation from `docs.aws.amazon.com`, selected against the AWS Certified Solutions Architect – Associate (SAA-C03) syllabus.
- **Design goal:** Keep the engine **corpus-agnostic**. AWS docs live strictly as data under `data/raw/`; nothing in `src/cairin/` should hardcode AWS-specific logic or assumptions.

### Core Principles
1. **Grounded answers only:** Every claim in a generated answer must cite a retrieved chunk (`[source/file_path#heading]`). If context is insufficient, abstain clearly instead of guessing.
2. **Idempotent ingestion:** Deterministic chunk IDs + content hashes so re-running ingestion skips unchanged files and updates changed ones cleanly.
3. **Hybrid retrieval:** Combine dense vector search with lexical BM25 (exact service names, API flags, CLI commands, error codes matter in technical docs).
4. **Swappable backends:** Put embeddings, vector store, reranker, and LLM generation behind small interfaces so local dev and cloud deployment use the same pipeline.
5. **Eval-driven:** Track retrieval quality (`Recall@k`, `MRR`, hit rate) and citation grounding on a small golden Q&A set before tuning chunking or prompts.

---

## 2. Branching Strategy (Strict Order)

Local work happens on `dev` and is merged into `main`. AWS work follows on a separate `cloud` branch:

| Branch | Scope | Status Rule |
|---|---|---|
| `dev` | **Day-to-day local development** (local embeddings, local vector store + BM25, FastAPI backend, **Chat UI**, eval harness) | All Track A work is committed here **first** |
| `main` | **Reviewed local implementation** | Updated only by merging `dev`, when the user approves |
| `cloud` | **AWS deployment & infrastructure** (IaC, containers, AWS storage/vector/LLM integrations, cloud benchmarks) | Branch from `main` **only after** local implementation is complete and verified |

**Rules for Claude Code:**
- Never commit directly to `main`. Commit to `dev`, and merge into `main` only when the user asks.
- Never add AWS deployment code, Terraform/CDK/CloudFormation, or cloud-only dependencies onto `dev` or `main`.
- Always check the active git branch (`git branch --show-current`) before making AWS/deployment changes.
- Do not start `cloud` branch work until `main` completes Track A (Phases 0–6) and passes local evaluation.

---

## 3. Living Documentation (Setup First)

Create and maintain these docs in `docs/` so decisions, benchmarks, and resume-worthy engineering lessons are captured continuously:

| File | Purpose | Update Trigger |
|---|---|---|
| `docs/RESULTS.md` | Evaluation & benchmark tables (`Recall@k`, `MRR`, latency, citation coverage, tuning deltas — local vs. AWS later) | After every eval run or retrieval/chunking change |
| `docs/LEARNINGS.md` | Errors hit, root causes, fixes, and system upgrades formatted for future reference & resume bullets (`Issue → Fix → Outcome`) | Whenever a meaningful bug is fixed or architecture is upgraded |
| `docs/DECISIONS.md` | Short Architecture Decision Records (ADRs): choice, rationale, alternatives rejected, and trade-offs | When selecting or changing core stack/design |
| `docs/KNOWN_ISSUES.md` | Accepted limitations: impact, planned action, and the phase where each was found | Whenever a limitation is found, accepted, or resolved |
| `docs/ARCHITECTURE.md` | System diagrams & deep-dive design notes (local on `main`, AWS deployment added on `cloud`) | At major phase milestones |
| `THIRD_PARTY_NOTICES.md` | Licenses of direct dependencies, models, and fonts | When one is added, removed, or replaced |
| `docs/CHANGELOG.md` | Concise milestone log per phase and branch | At the end of each completed phase |

> Never invent or estimate numbers in `docs/RESULTS.md` or `docs/LEARNINGS.md` — record only measured outputs from real runs.

---

## 4. Repository Structure

```text
cairin/
├── CLAUDE.md                 # Project architecture, branching rules & data sources
├── README.md                 # Setup, usage & architecture overview
├── LICENSE                   # MIT License
├── THIRD_PARTY_NOTICES.md    # Licenses of dependencies, models, and fonts
├── docs/
│   ├── README.md             # Overview of the documentation
│   ├── assets/icon.svg       # Icon in the README, the same as in the chat page
│   ├── ARCHITECTURE.md       # Diagrams & deep-dive architecture docs
│   ├── DECISIONS.md          # Lightweight ADRs (what, why, trade-offs)
│   ├── RESULTS.md            # Eval metrics & experiment comparison tables
│   ├── LEARNINGS.md          # Bugs, upgrades & resume-worthy engineering notes
│   ├── KNOWN_ISSUES.md       # Accepted limitations & when to address them
│   └── CHANGELOG.md          # Milestone log across phases & branches
├── Makefile                  # Build, create, and remove the AWS application (`cloud` only)
├── Dockerfile                # Backend image for AWS (`cloud` branch only)
├── .dockerignore             # Allows only the code into the image
├── infra/                    # Terraform files for AWS: budget, image, index copy (`cloud` only)
│   └── app/                  # The running application, created and destroyed for each use
├── pyproject.toml            # Dependencies & tool config (ruff, pytest)
├── .env.example              # Environment variable template (no real secrets)
├── .gitignore                # Must ignore .env, data/ (except data/eval/), .venv/, node_modules/
├── scripts/
│   ├── fetch_data.py         # Resumable downloader for the Tier 1/2/3 guides
│   └── load_test.py          # Simultaneous questions (`cloud` only)
├── src/
│   └── cairin/
│       ├── __init__.py
│       ├── aws.py            # Start on AWS: keys for Bedrock (`cloud` only)
│       ├── config.py         # Pydantic Settings loaded from env / .env
│       ├── models.py         # Shared dataclasses/schemas (Document, Chunk, SearchResult, Answer)
│       ├── ingestion/
│       │   ├── loader.py     # Read the .md files under data/raw/<tier>/<source>
│       │   ├── markdown.py   # Parse .md files preserving heading hierarchy
│       │   └── pipeline.py   # Orchestrate load -> parse -> chunk -> embed -> sync indexes
│       ├── chunking/
│       │   └── splitter.py   # Heading-aware recursive splitter with token overlap
│       ├── embeddings/
│       │   ├── base.py       # Embedder protocol
│       │   └── providers.py  # Local (sentence-transformers) / API embedders
│       ├── store/
│       │   ├── base.py       # Protocols for both searches
│       │   ├── vector.py     # Chroma persistent store
│       │   ├── bm25.py       # BM25 index on SQLite FTS5
│       │   └── postgres.py   # Shared index in PostgreSQL, and the copy to it (`cloud` only)
│       ├── retrieval/
│       │   ├── hybrid.py     # RRF (Reciprocal Rank Fusion) over vector + BM25
│       │   ├── rewrite.py    # Rewrite follow-ups as standalone questions (Phase 6)
│       │   └── rerank.py     # Optional local cross-encoder reranker
│       ├── generation/
│       │   ├── base.py       # LLMClient protocol + OpenAI-compatible client
│       │   ├── prompts.py    # Grounded system/user prompts enforcing citations
│       │   └── answer.py     # Assemble context, generate answer, validate citations
│       ├── eval/
│       │   ├── dataset.py    # Golden Q&A loader (JSONL)
│       │   └── metrics.py    # Recall@k, MRR, hit rate, citation coverage
│       ├── api/
│       │   └── app.py        # FastAPI service (/health, /query)
│       └── cli.py            # Typer CLI (ingest, query, eval, serve)
├── frontend/                 # React + Vite + TypeScript Chat UI (deployed to AWS Amplify on `cloud`)
│   ├── package.json
│   ├── .env.example          # VITE_API_BASE_URL
│   └── src/
│       ├── components/       # ChatMessage, CitationCard, SourcePanel, SidebarFilters, InputBar
│       ├── lib/api.ts        # Typed HTTP client for FastAPI (/health, /query)
│       ├── lib/citations.ts  # Turn [n] markers into links to source cards
│       └── App.tsx
├── data/                     # Gitignored (except small eval fixtures if desired)
│   ├── raw/
│   │   ├── tier1/<source>    # Downloaded Tier 1 guides
│   │   ├── tier2/<source>    # Downloaded Tier 2 guides
│   │   └── tier3/<source>    # Downloaded Tier 3 guides (optional)
│   ├── processed/            # Normalized JSONL chunks (optional cache)
│   ├── indexes/              # Persisted vector DB & BM25 index files
│   └── eval/
│       ├── golden.jsonl      # Curated test questions with expected source refs
│       ├── coverage.jsonl    # Questions for the guides that golden.jsonl barely covers
│       └── robustness.jsonl  # Untidy, misleading, manipulative, and follow-up questions
└── tests/
    ├── conftest.py           # Small corpus with real indexes, shared by several tests
    ├── test_aws.py
    ├── test_load_test.py
    ├── test_postgres.py      # Skipped without CAIRIN_TEST_DATABASE_URL
    ├── test_cli.py
    ├── test_models.py        # Wrappers of the embedder and reranker
    ├── test_markdown.py
    ├── test_fetch_data.py
    ├── test_config.py
    ├── test_loader.py
    ├── test_splitter.py
    ├── test_bm25.py          # Includes FTS5 query escaping
    ├── test_pipeline.py      # Changed and removed files leave no stale chunks
    ├── test_hybrid.py
    ├── test_prompts.py       # Includes the citation check
    ├── test_llm.py
    ├── test_eval.py
    ├── test_rewrite.py
    └── test_api.py
```

---

## 5. Architecture & Data Flow

```text
Ingestion Path
  data/raw/{tier}/{source}
    → loader.py (read .md files, hash each file)
    → pipeline.py (compare file_hash: skip unchanged; delete old chunks of changed or removed files)
    → markdown.py (extract clean text + heading breadcrumb)
    → splitter.py (heading-aware chunks + overlap + deterministic chunk_id)
    → embeddings/ (batch embed chunks)
    → store/vector.py + store/bm25.py (persist indexes + metadata)

Query Path
  React Chat UI (frontend/)
    → FastAPI POST /query (src/cairin/api/app.py, CORS enabled)
    → retrieval/hybrid.py (dense top-k + BM25 top-k → Reciprocal Rank Fusion)
    → retrieval/rerank.py (optional: narrow top-N → top-K)
    → generation/prompts.py (strictly grounded context with numbered sources: [1], [2], ...)
    → generation/answer.py (LLM answer; reject unknown numbers, map valid ones to full citations)
    → React UI renders answer + expandable citation cards (source, path, heading, score)
```

---

## 6. Default Tech Stack (Swappable)

Keep defaults lightweight and local-first so everything runs without paid cloud infra during development:

- **Language & packaging:** Python 3.11+, `uv`
- **Config & schemas:** `pydantic`, `pydantic-settings`
- **Vector store:** `chromadb` in persistent local mode (behind `VectorStore` protocol)
- **Tokenizer:** `tokenizers` 0.x, to measure chunks exactly as the embedder does (1.x conflicts with `sentence-transformers`)
- **Lexical search:** SQLite FTS5 (`sqlite3` standard library, built-in `bm25()`); always quote user terms so punctuation is not parsed as query syntax
- **Reranking:** Local cross-encoder; the 8-bit version on `onnxruntime` when there is no GPU
- **Embeddings:** Local `sentence-transformers` (default: `BAAI/bge-small-en-v1.5`, 512-token input limit)
- **LLM generation:** Behind `LLMClient` protocol, with one adapter for any OpenAI-compatible endpoint (OpenAI, Ollama, OpenRouter, vLLM, etc.) set by base URL, key, and model
- **Chat UI (primary):** React + Vite + TypeScript (`frontend/`) — decoupled over HTTP (`VITE_API_BASE_URL` → FastAPI `POST /query`), with chat history that gives follow-up questions their context, inline citations, source cards that open the passage in a side panel, and sidebar tier/source filters (built locally on `main`, deployed to **AWS Amplify** on `cloud`)
- **Backend API & CLI:** `fastapi` (with CORS) + `uvicorn`; `typer` for `ingest` / `eval` / `serve`
- **Testing & linting:** `pytest`, `ruff`

---

## 7. Configuration (`.env.example`)

```env
# Paths
CAIRIN_DATA_DIR=./data
CAIRIN_INDEX_DIR=./data/indexes
CAIRIN_DATABASE_URL=           # optional PostgreSQL with a published index; empty: local index

# Chunking
CAIRIN_CHUNK_SIZE=450          # max tokens per chunk, breadcrumb included (embedder limit: 512)
CAIRIN_CHUNK_OVERLAP=60        # overlap tokens between consecutive chunks

# Embeddings
CAIRIN_EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
CAIRIN_QUERY_INSTRUCTION=Represent this sentence for searching relevant passages:

# Retrieval
CAIRIN_VECTOR_TOP_K=20
CAIRIN_BM25_TOP_K=20
CAIRIN_FINAL_TOP_K=6           # 12 is better with a context limit of 16,384 tokens or more
CAIRIN_RERANK_MODEL=cross-encoder/ms-marco-MiniLM-L6-v2   # empty: no reranking

# Generation (any OpenAI-compatible endpoint)
CAIRIN_LLM_BASE_URL=https://api.openai.com/v1
CAIRIN_LLM_API_KEY=
CAIRIN_LLM_MODEL=
CAIRIN_LLM_REASONING_EFFORT=   # optional; "none" turns off thinking in models such as Qwen3
CAIRIN_LLM_RETRY_AFTER=0        # seconds until a silent model is asked once more; 0: never (AWS: 15)

# Frontend (in frontend/.env.example)
VITE_API_BASE_URL=http://localhost:8000
```

---

## 8. Data Contract & Chunk Schema

Every chunk persisted in both the vector store and BM25 index must carry:

| Field | Type | Description |
|---|---|---|
| `chunk_id` | `str` | Deterministic SHA-256 hash of `source + file_path + chunk_index + content_hash` |
| `content_hash` | `str` | SHA-256 hash of normalized chunk text |
| `file_hash` | `str` | SHA-256 hash of the source file (decides skip vs. re-index) |
| `text` | `str` | Cleaned chunk content (prepended with heading breadcrumb for better retrieval) |
| `source` | `str` | Folder name of the guide, e.g., `s3` |
| `tier` | `str` | `tier1`, `tier2`, or `tier3` |
| `file_path` | `str` | Path relative to the source folder |
| `heading` | `str` | Nearest section/heading breadcrumb (e.g., `Encryption > SSE-KMS`) |
| `token_count` | `int` | Token count from the embedder's tokenizer |

Citation format returned to users: `[<source>/<file_path>#<heading>]`. The LLM only sees and writes source numbers (`[1]`); code maps them to this format.

**Re-index rule:** when a file changes, delete all of its chunks from both indexes before inserting new ones. When a file is removed, delete its chunks. Never rely on upsert alone: changed text gets a new `chunk_id`, which would leave the old chunk searchable.

---

## 9. Raw Data Sources (AWS Docs Corpus)

> **Data rules**
> - Use only the official guides below. Do **not** ingest or commit copyrighted course slides or PDFs.
> - Do **not** commit or redistribute downloaded documentation (`data/raw/` must stay gitignored). Review the AWS site terms before any public deployment.
> - Do **not** use the `awsdocs` GitHub repositories. AWS retired most of them in 2023 and deleted their content.
> - Refresh the corpus deliberately, not routinely, and record the date in `docs/RESULTS.md`. Scores from different corpus versions are not directly comparable.

### Tier 1 — Core SAA-C03 (Default Fetch)
| Domain / Topic | Source | Guide |
|---|---|---|
| IAM & Advanced Identity | `iam` | `https://docs.aws.amazon.com/IAM/latest/UserGuide/` |
| EC2 (Basics / Associate / Storage) | `ec2` | `https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/` |
| High Availability & Auto Scaling | `ec2-auto-scaling` | `https://docs.aws.amazon.com/autoscaling/ec2/userguide/` |
| Amazon VPC & Networking | `vpc` | `https://docs.aws.amazon.com/vpc/latest/userguide/` |
| Amazon S3 (Basics / Advanced / Security) | `s3` | `https://docs.aws.amazon.com/AmazonS3/latest/userguide/` |
| Amazon RDS | `rds` | `https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/` |
| Amazon Aurora | `aurora` | `https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/` |
| Amazon DynamoDB | `dynamodb` | `https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/` |
| Amazon Route 53 | `route53` | `https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/` |
| Amazon CloudFront | `cloudfront` | `https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/` |
| AWS Lambda | `lambda` | `https://docs.aws.amazon.com/lambda/latest/dg/` |
| Amazon API Gateway | `api-gateway` | `https://docs.aws.amazon.com/apigateway/latest/developerguide/` |

### Tier 2 — Security, Governance, Containers, Messaging & Operations
| Domain / Topic | Source | Guide |
|---|---|---|
| AWS KMS (Encryption) | `kms` | `https://docs.aws.amazon.com/kms/latest/developerguide/` |
| AWS WAF & Shield Advanced | `waf-shield` | `https://docs.aws.amazon.com/waf/latest/developerguide/` |
| AWS Organizations & SCPs | `organizations` | `https://docs.aws.amazon.com/organizations/latest/userguide/` |
| Amazon CloudWatch | `cloudwatch` | `https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/` |
| Amazon EKS | `eks` | `https://docs.aws.amazon.com/eks/latest/userguide/` |
| Amazon ECS | `ecs` | `https://docs.aws.amazon.com/AmazonECS/latest/developerguide/` |
| AWS CloudFormation | `cloudformation` | `https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/` |
| AWS Systems Manager (SSM) | `systems-manager` | `https://docs.aws.amazon.com/systems-manager/latest/userguide/` |
| Elastic Load Balancing (Overview) | `elb` | `https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/` |
| Application Load Balancer | `elb-application` | `https://docs.aws.amazon.com/elasticloadbalancing/latest/application/` |
| Network Load Balancer | `elb-network` | `https://docs.aws.amazon.com/elasticloadbalancing/latest/network/` |
| Gateway Load Balancer | `elb-gateway` | `https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/` |
| Amazon EBS | `ebs` | `https://docs.aws.amazon.com/ebs/latest/userguide/` |
| Amazon SQS | `sqs` | `https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/` |
| Amazon SNS | `sns` | `https://docs.aws.amazon.com/sns/latest/dg/` |
| Amazon Kinesis Data Streams | `kinesis-data-streams` | `https://docs.aws.amazon.com/streams/latest/dev/` |
| AWS CloudTrail | `cloudtrail` | `https://docs.aws.amazon.com/awscloudtrail/latest/userguide/` |
| AWS Config | `config` | `https://docs.aws.amazon.com/config/latest/developerguide/` |
| Amazon FSx for Windows File Server | `fsx-windows` | `https://docs.aws.amazon.com/fsx/latest/WindowsGuide/` |
| AWS Snowball Edge | `snowball-edge` | `https://docs.aws.amazon.com/snowball/latest/developer-guide/` |
| Amazon Redshift | `redshift` | `https://docs.aws.amazon.com/redshift/latest/mgmt/` |

### Tier 3 — Architecture Guidance (Optional)
| Domain / Topic | Source | Guide |
|---|---|---|
| AWS Well-Architected Framework | `well-architected` | `https://docs.aws.amazon.com/wellarchitected/latest/framework/` |

### Fetch Commands (Resumable)

`scripts/fetch_data.py` is the single source of truth for the guide list. It reads each guide's `toc-contents.json` and downloads every page as Markdown.

```bash
uv run python scripts/fetch_data.py tier1             # Whole tier; existing pages are skipped
uv run python scripts/fetch_data.py tier1 s3 iam      # Selected guides only
uv run python scripts/fetch_data.py tier1 --refresh   # Download the latest versions
```

---

## 10. Implementation Phases

Build incrementally — verify each phase and update `docs/CHANGELOG.md` / `docs/RESULTS.md` / `docs/LEARNINGS.md` before starting the next.

### Track A — `dev` Branch, Merged into `main` (Local Implementation, Complete First)
0. **Phase 0 — Docs & Repo Hygiene:** Create `docs/RESULTS.md`, `docs/LEARNINGS.md`, `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/CHANGELOG.md`, `.gitignore`, `.env.example`, and `scripts/fetch_data.py`.
1. **Phase 1 — Scaffold & Data Fetch:** Create `pyproject.toml`, `config.py`, `models.py`. Fetch Tier 1 (start with `s3` and `iam` to iterate fast).
2. **Phase 2 — Ingestion & Chunking:** Implement `loader.py`, `markdown.py`, and heading-aware `splitter.py` with unit tests. Inspect chunk count, length distribution, and metadata quality.
3. **Phase 3 — Hybrid Indexing & Retrieval:** Add local embedder, persistent vector store, BM25 index, and Reciprocal Rank Fusion (`hybrid.py`). Write the first ~10 golden questions, with expected sources as file + heading (not `chunk_id`, which changes with chunking). Verify with `cairin query --retrieval-only`.
4. **Phase 4 — Grounded Generation, API & React Chat UI:** Add `LLMClient` adapter, citation-enforcing prompt templates, FastAPI endpoints (`/health`, `/query` with CORS; ingestion stays CLI-only), and the React + Vite + TypeScript Chat UI (`frontend/`) with display-only chat history and expandable citation cards.
5. **Phase 5 — Evaluation Harness:** Grow `data/eval/golden.jsonl` to 20–30 realistic questions spanning multiple guides, including some the corpus cannot answer (to test abstention), compute `Recall@k`, `MRR`, and citation coverage, and record baseline metrics in `docs/RESULTS.md`.
6. **Phase 6 — Full Corpus, Follow-ups & Polish:** Ingest full Tier 1 → Tier 2, add follow-up questions (`rewrite.py`: the LLM rewrites a follow-up as a standalone question using recent messages, before retrieval), add reranking (`rerank.py`) only if eval shows relevant chunks ranked too low, polish Chat UI filters/error states (empty corpus, backend down, low-confidence abstention), and log final local benchmarks.

### Track B — `cloud` Branch (AWS Deployment, Starts Only After Track A)
1. Branch `cloud` from the completed, verified `main` branch.
2. Containerize Cairin backend and add AWS deployment IaC (e.g., Terraform/CDK).
3. Wire AWS-managed storage, vector/search backend, and LLM provider behind existing interfaces.
4. Deploy `frontend/` to **AWS Amplify** pointing `VITE_API_BASE_URL` at the deployed backend API.
5. Run the same `data/eval/golden.jsonl` benchmark against AWS, and compare cost/latency/quality vs. local in `docs/RESULTS.md` and `docs/LEARNINGS.md`.

---

## 11. Working Conventions for Claude Code

- **No speculative abstraction:** Build the minimal interface needed for the current phase; do not add unused cloud adapters or UI frameworks prematurely.
- **No secrets in git:** Never hardcode API keys or commit `.env`, `data/raw/`, or `data/indexes/`.
- **Branch discipline:** Confirm the active branch before touching AWS/deployment code (`dev` and `main` = local only, `cloud` = AWS).
- **Document as you go:** Record real eval numbers in `docs/RESULTS.md`, bugs/fixes/upgrades in `docs/LEARNINGS.md`, and stack choices in `docs/DECISIONS.md` (never fabricate metrics).
- **Track every known limitation:** Record it in `docs/KNOWN_ISSUES.md` in the same change that introduces or finds it; mentioning it in chat is not enough. Review the open issues at the start and end of each phase.
- **Offline unit tests:** Unit tests in `tests/` must run without network calls, API keys, or downloaded `data/raw/` content (use small inline fixtures).
- **Respect corpus-agnostic boundaries:** Keep AWS-specific names/lists in `scripts/fetch_data.py`, `data/`, and docs — never inside `src/cairin/`.
- **Verify before claiming done:** Run `uv run ruff check .` and `uv run pytest` after code changes.
- **Ask before big shifts:** Confirm with the user before adding paid cloud services, changing the vector DB choice, or switching frontend frameworks (React + Vite + TypeScript is locked in).

### Code Comments & Documentation

The project owner reads this code to understand it. Write for that reader.

- **Every function, class, and module gets a documentation comment** in the language's multiline form:
  - TypeScript / TSX: `/** ... */`
  - Python: `"""..."""` docstrings (Python has no `/** */` syntax)
  - Shell: a `#` block above each function and at the top of the script
- **Keep it medium length:** usually 2–6 lines. Say what it does and why it exists, then any parameter, return value, or error that is not obvious from the signature.
- **Inline comments explain why, not what:** use them for non-obvious logic, limits, and trade-offs. Do not narrate the code line by line.
- **Keep comments true:** update them in the same change as the code.
- **Professional tone everywhere** (comments, `docs/`, README, commit messages): plain, precise English with full sentences. No slang, emojis, jokes, or marketing language.

```python
def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    """
    Merge several ranked lists of chunk IDs into one.

    Vector and BM25 scores use different scales, so they cannot be added
    directly. This uses only each chunk's position in each list. A higher
    `k` reduces the advantage of the very top positions.
    """
```

```ts
/**
 * Send a question to the backend and return the cited answer.
 *
 * Throws an ApiError when the backend is unreachable or rejects the
 * request, so the chat can show a retry message.
 */
export async function askQuestion(question: string): Promise<Answer> {
```

---

## 12. Common Commands (Target Interface)

```bash
uv sync                                        # Install dependencies
uv run python scripts/fetch_data.py tier1      # Download the Tier 1 guides
uv run cairin ingest --tier tier1              # Parse, chunk, embed & index
uv run cairin query "How does SSE-KMS differ from SSE-S3?"
uv run cairin query "..." --retrieval-only     # Inspect retrieved chunks & scores
uv run cairin eval --dataset data/eval/golden.jsonl
uv run cairin serve                            # Start FastAPI backend (:8000)
cd frontend && npm install && npm run dev      # Start React Chat UI (:5173)
uv run ruff check . && uv run pytest           # Lint & test backend
```
