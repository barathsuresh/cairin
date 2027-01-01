# Architecture

Cairin has two independent flows. Ingestion prepares documents in advance, and the query flow answers questions from the prepared indexes. This document describes the local design first, and then the deployment on AWS.

## Contents

- [Ingestion](#ingestion)
- [Query](#query)
- [Consistency Between the Indexes](#consistency-between-the-indexes)
- [Answers and Citations](#answers-and-citations)
- [Follow-up Questions](#follow-up-questions)
- [Evaluation](#evaluation)
- [Deployment on AWS](#deployment-on-aws)
- [Boundaries](#boundaries)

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
  -> POST /query        the question, the selected guides, and the last 3 answered exchanges
  -> Rewrite            only for follow-ups: the LLM writes a standalone question
  -> Guide filter       optional; applied inside both searches, before their result limits
  -> Hybrid retrieval   top 20 from each index, merged by Reciprocal Rank Fusion; duplicates removed
  -> Reranking          a local cross-encoder scores each candidate; compressed if there is no GPU
  -> Prompt             best 6 chunks (a setting), numbered as sources
  -> LLM                answer from the sources, or abstain
  -> Citation check     remove unknown numbers; renumber the rest in order of appearance
  -> Support check      list names and numbers that no cited passage contains
  -> React chat UI      answer with source cards
```

## Consistency Between the Indexes

Each file is written to Chroma first and to SQLite last. SQLite records which version of each file is complete, including the chunk settings that were used. If ingestion stops partway, the file has no current record, so the next run indexes it again. Changing the chunk settings has the same effect for every file.

The vector store remembers which embedding model created it and refuses to open with another one.

## Answers and Citations

The model sees numbered passages without file paths, so it cannot invent a path. In the checked answer, `[n]` always refers to the nth source in the response. If no valid citation remains, the reply is replaced by the abstention message. If the model fails or stops early, the API returns HTTP 502 with a message that is safe to display.

The API runs requests in several threads. Searches take turns, because they share the embedding model and the database connection. Calls to the language model can overlap.

The support check looks for exact names and numbers in the cited passages. The chat UI shows a warning that names the missing ones. It can raise a false alarm, for example for a number repeated from the question, so the answer remains visible.

## Follow-up Questions

A question such as "And what is the maximum?" cannot be searched on its own. When a question has a history, the LLM first rewrites it as a standalone question, using the last three exchanges. The rewritten question is used for both the search and the answer, and the chat UI displays it. If the rewrite is empty, has several lines, or is much longer than the original, the original question is used.

The backend does not store conversations. The chat UI sends the history with each question and keeps it in memory only. It does not render HTML or load images from answers and passages.

## Evaluation

Each question lists every section that answers it, a pattern that a correct answer must contain, an optional guide filter, and optional earlier messages for a follow-up. Sections are used instead of chunk IDs, so the questions remain valid when the chunk settings change. `cairin eval` uses the same search, prompt, and citation check as the API.

The automatic checks can miss a wrong answer. The command therefore prints every answer for review.

## Deployment on AWS

Terraform creates the application for a period of use, and `make down` removes it. Decisions 16 and 17 explain the choice.

```mermaid
flowchart TB
    U[Browser] -->|HTTPS| CF[CloudFront]
    CF --> S3P[(S3: chat page)]
    CF -->|private connection| LB[Load balancer]
    LB --> SV[1 to 8 EC2 servers:<br/>API and search models]
    SV --> DB[(RDS PostgreSQL:<br/>shared index)]
    SV --> BR[Amazon Bedrock:<br/>Gemma 4 31B]
```

| Part | Purpose |
|---|---|
| CloudFront | The only public address. It delivers the chat page and passes `/query` and `/health` to the load balancer. |
| S3 | Holds the chat page, and a copy of the index for the first start. |
| Application Load Balancer | Sends each question to the server with the fewest open questions, and stops using a server that does not answer. |
| EC2 Auto Scaling group | Runs one to eight `c8g.xlarge` servers. Each one holds both search models and searches for one question at a time. |
| RDS for PostgreSQL | Holds the text, the vectors (pgvector), and the word index. All servers share it. |
| Amazon Bedrock | Writes the answers. Each request is signed with a short-term key, so no key is stored. |
| ECR, Secrets Manager, CloudWatch | Hold the container image, the database password, and the logs of seven days. |

### Start

1. Terraform creates the network, the database, the load balancer, the first server, and the website.
2. The first server finds an empty database and loads the index from S3 in one transaction. Later servers skip this step.
3. The server starts the container. The load balancer uses it after two successful health checks.

### Scaling

AWS adds servers when each one receives more than 15 questions a minute, which is about a quarter of what it can answer since reranking became faster (`KNOWN_ISSUES.md`, issue 36). Processor use is not a suitable signal (see `LEARNINGS.md`, entry 13). A new server answers about two minutes after it is requested. A failed server is replaced automatically. About 16 minutes after the load ends, AWS begins to remove the additional servers.

### Network and access

The load balancer and the database have no public address. The servers have one for outgoing connections only, and accept connections only from the load balancer. There is no login, and CloudFront and the load balancer use HTTP inside the private network (see `KNOWN_ISSUES.md`, issue 30).

### Cost control

The servers stop four hours after the application is created. The database and the load balancer are billed until `make down`. A monthly budget, which remains after the removal, sends an email when the limit is approached.

## Boundaries

- The embedder, vector store, and LLM client sit behind small protocols, so the deployment on AWS can replace them.
- The code in `src/cairin/` does not depend on the topic of the documents. `aws.py` is the only module for AWS; it starts the API there and signs the requests to Amazon Bedrock. Corpus details belong in `scripts/fetch_data.py`, `data/`, and the documentation.
- The citation check confirms that a cited source exists. It does not prove that the source supports the claim; evaluation covers that.
