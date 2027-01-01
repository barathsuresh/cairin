# Learnings

Significant problems, their causes, and how they were resolved.

## Overview

| # | Problem | Date | Phase |
|---|---|---|---|
| 1 | [Most corpus repositories no longer contained documentation](#1-most-corpus-repositories-no-longer-contained-documentation) | 2026-12-28 | 0 |
| 2 | [The newest tokenizer release was incompatible with the embedding library](#2-the-newest-tokenizer-release-was-incompatible-with-the-embedding-library) | 2026-12-28 | 2 |
| 3 | [Divider lines produced chunks without content](#3-divider-lines-produced-chunks-without-content) | 2026-12-28 | 2 |
| 4 | [Common words misled the exact-word search](#4-common-words-misled-the-exact-word-search) | 2026-12-28 | 3 |
| 5 | [A null character in a question caused a search error](#5-a-null-character-in-a-question-caused-a-search-error) | 2026-12-28 | 3 |
| 6 | [A guide filter made exact-word search up to 1,500 times slower](#6-a-guide-filter-made-exact-word-search-up-to-1500-times-slower) | 2026-12-28 | 4 |
| 7 | [Automatic scores hid wrong answers](#7-automatic-scores-hid-wrong-answers) | 2026-12-28 | 5 |
| 8 | [A second model revealed a gap in the citation check](#8-a-second-model-revealed-a-gap-in-the-citation-check) | 2026-12-28 | 5 |
| 9 | [A correct answer was discarded because of where its citation was](#9-a-correct-answer-was-discarded-because-of-where-its-citation-was) | 2026-12-29 | 6 |
| 10 | [Simultaneous requests sometimes reported an empty index](#10-simultaneous-requests-sometimes-reported-an-empty-index) | 2026-12-30 | After 6 |
| 11 | [Probing with unusual input found defects that good results had hidden](#11-probing-with-unusual-input-found-defects-that-good-results-had-hidden) | 2026-12-30 | After 6 |
| 12 | [A faster setting for the reranker was slower in the real container](#12-a-faster-setting-for-the-reranker-was-slower-in-the-real-container) | 2026-12-30 | Track B, step 1 |
| 13 | [Processor use was the wrong signal for automatic scaling](#13-processor-use-was-the-wrong-signal-for-automatic-scaling) | 2027-01-01 | Track B, load test |
| 14 | [The first Auto Scaling group of an AWS account failed to start a server](#14-the-first-auto-scaling-group-of-an-aws-account-failed-to-start-a-server) | 2027-01-01 | Track B, first deployment |
| 15 | [Rare, very slow answers came from the language model](#15-rare-very-slow-answers-came-from-the-language-model) | 2027-01-01 | Track B, load test |

## 1. Most corpus repositories no longer contained documentation

**Date:** 2026-12-28 | **Phase:** 0

- **Issue:** The planned shallow clones would have downloaded almost no documentation. Of the 20 Tier 1 and Tier 2 repositories, 18 held only two to four small Markdown files. The Lambda repository held sample code but no guide.
- **Root cause:** AWS retired its documentation on GitHub in 2023 and deleted the content from the latest commits. A clone would still have succeeded, so the failure would have been silent.
- **First fix:** Located the last commit of each repository that still contained the documentation and pinned the download to it. This worked, but most of the content dated from 2023.
- **Final fix:** Found that the live AWS documentation site publishes a table of contents for each guide and serves every page as Markdown. `scripts/fetch_data.py` now downloads the current guides from there.
- **Outcome:** The first run downloaded all 1,554 pages of the S3 and IAM guides in 40 seconds with no failures. The change also covers services that the repositories lacked and removes the need for an AsciiDoc parser.
- **Lesson:** Check that a data source contains the expected content, not only that it can be downloaded. The live site was first rejected on the untested assumption that it required HTML parsing.

## 2. The newest tokenizer release was incompatible with the embedding library

**Date:** 2026-12-28 | **Phase:** 2

- **Issue:** The token counter failed on real pages although all unit tests passed.
- **Root cause:** `tokenizers` 1.0 replaced the API that the code used. The tests use a simple word counter to stay offline, so they did not call the real library.
- **Fix:** Restricted the dependency to versions below 1.0. Resolving the planned dependencies showed that `sentence-transformers` also requires a 0.x version.
- **Outcome:** The conflict was removed before the embedding work began. Each phase is also checked against real documents, not only by unit tests.

## 3. Divider lines produced chunks without content

**Date:** 2026-12-28 | **Phase:** 2

- **Issue:** Some chunks contained only a heading and a line such as `------` or `****`.
- **Root cause:** The source pages contain dividers and empty emphasis, which the parser treated as text.
- **Fix:** The parser now drops these lines outside code blocks and tables.
- **Outcome:** The S3 and IAM guides produce 14,800 chunks instead of 14,946. The problem was found by reading sample chunks, not from the size statistics.

## 4. Common words misled the exact-word search

**Date:** 2026-12-28 | **Phase:** 3

- **Issue:** For "How many parts can an S3 multipart upload have?", hybrid search ranked the page with the answer ninth, although vector search alone ranked it first.
- **Root cause:** BM25 also matched words such as "how", "many", and "have". Long passages that contained them outranked the short page with the answer, and the merge carried this error into the final ranking.
- **Fix:** Common English words are removed from the BM25 query, unless the question contains nothing else.
- **Outcome:** The page moved from ninth to second place. Hybrid search found the correct section for 8 of 10 questions instead of 6. One other question dropped from first to third place, which is still within the results that are used.

## 5. A null character in a question caused a search error

**Date:** 2026-12-28 | **Phase:** 3

- **Issue:** A question that contained a null character raised a database error.
- **Root cause:** SQLite ends a query at a null character, which left a quotation mark open.
- **Fix:** Null characters are replaced with spaces before the query is built.
- **Outcome:** A test with unusual input found the problem before the search was exposed through an API.

## 6. A guide filter made exact-word search up to 1,500 times slower

**Date:** 2026-12-28 | **Phase:** 4

- **Issue:** With both guides selected, an exact-word search took between 2 and 17 seconds, compared with 2 to 11 ms without a filter.
- **Root cause:** SQLite used the list of allowed chunks to drive the search, and so searched the text index once for every chunk. The query plan showed this.
- **Fix:** One plus sign (`+rowid IN ...`) prevents that plan. SQLite now searches the text index once and then checks each match against the list.
- **Outcome:** The slowest test question fell from about 16,800 ms to 12 ms, with identical results. The unit tests had passed, because their index contains only a few chunks; measuring on the real index found the problem.

## 7. Automatic scores hid wrong answers

**Date:** 2026-12-28 | **Phase:** 5

- **Issue:** The automatic check rated 23 of 24 answers as correct in the baseline. Reading them showed that only 21 were.
- **Root cause:** The check looks for an expected fact. An answer can contain that fact and still include a wrong claim, or come from the model's memory instead of the documents.
- **Fix:** The evaluation prints every answer for review. It also reports exact names and numbers that no cited passage contains.
- **Outcome:** The additional check identified the answer that was written from memory. The other wrong answer was found only by reading, so automatic scores are reported together with a manual count.

## 8. A second model revealed a gap in the citation check

**Date:** 2026-12-28 | **Phase:** 5

- **Issue:** `llama3.1:8b` replied to one question with only "[1] [2]", and this was accepted as an answer.
- **Root cause:** The check required a valid citation, but not any text.
- **Fix:** A reply without words is now replaced by the abstention message, and a test covers it.
- **Outcome:** The gap was found because a second model was evaluated. `qwen3:8b` never produced such a reply.

## 9. A correct answer was discarded because of where its citation was

**Date:** 2026-12-29 | **Phase:** 6

- **Issue:** The question about denying requests without HTTPS was declined, although the search ranked the right section first.
- **Root cause:** The model had answered and cited its source, but wrote the citation on the last line inside a code block. The citation check ignores code, so it found no citation and replaced the answer with the abstention message.
- **Fix:** Citations alone on the last line of a code block are moved below the block before the check. A test covers it.
- **Outcome:** Reading the raw reply of the model showed that the refusal came from Cairin and not from the model. Declined answers should be examined at this level before the prompt or the search is changed.

## 10. Simultaneous requests sometimes reported an empty index

**Date:** 2026-12-30 | **Phase:** After 6

- **Issue:** When requests overlapped, `/health` returned an empty list of guides in 9 of 400 calls. The chat UI would then have said that no documents are indexed.
- **Root cause:** The API threads share one SQLite connection. The search was protected by a lock, but the list of guides was not, so two reads could disturb each other.
- **Fix:** The lock is now inside the index class, around every read that the API uses. A test with eight threads failed in three of three runs before the change.
- **Outcome:** 0 of 400 calls failed afterwards. All earlier tests had passed, because each of them sent one request at a time.

## 11. Probing with unusual input found defects that good results had hidden

**Date:** 2026-12-30 | **Phase:** After 6

- **Issue:** 94 tests passed and the evaluation scores were high, but a script with unusual input found nine defects. Examples are citations written as `[1-3]`, which caused a good answer to be discarded, and half of a Unicode character pair, which caused an unexplained error.
- **Root cause:** The tests and the evaluation used only well-formed input and the reply style of two models.
- **Fix:** Each defect received a failing test first, and then a correction. Twenty deliberate errors were then placed in copies of the code; the tests noticed 18, and two tests were improved to notice the others.
- **Outcome:** The suite grew from 94 to 141 tests. A test that has never failed does not show that it can detect an error.

## 12. A faster setting for the reranker was slower in the real container

**Date:** 2026-12-30 | **Phase:** Track B, step 1

- **Issue:** In a container with 2.3 processors, a search took 3.1 s, nearly all of it for reranking. Scoring one passage at a time was faster in a separate test, but the finished container then needed 4.9 s.
- **Root cause:** Two effects were mixed. A batch pads every passage to the longest one, which wastes work without a GPU. PyTorch also started 12 threads, one for each visible processor, although only 2.3 were available. Many small steps suffer more from this than a few large ones. The separate test had been limited to three visible processors.
- **Fix:** Without a GPU, passages are scored one at a time. The container starts three threads.
- **Outcome:** The median search time fell from 3.1 s to 1.2 s, with identical results for 52 questions. A change must be measured in the setup that will be used, not only in a test of one part.

## 13. Processor use was the wrong signal for automatic scaling

**Date:** 2027-01-01 | **Phase:** Track B, load test

- **Issue:** With 20 people asking at the same time, answers took 19 s, but AWS added only one server about every five minutes.
- **Root cause:** A server searches for one question at a time, so its processors stay near 70% however long the queue is. Compared with the target of 60%, the load always looked only slightly too high.
- **Fix:** The rule now counts the questions for each server and minute, with a target of half of what a server can answer.
- **Outcome:** AWS requested 8 servers after 9 minutes instead of 5 after 16 minutes. The median answer time fell from 36 s with one server to 4.7 s with eight.

## 14. The first Auto Scaling group of an AWS account failed to start a server

**Date:** 2027-01-01 | **Phase:** Track B, first deployment

- **Issue:** Terraform stopped with "Access denied" for the role of the Auto Scaling service, although AWS started the server one minute later.
- **Root cause:** AWS creates this role together with the first Auto Scaling group of an account. It was probably not ready at the first attempt, and Terraform treats one failed attempt as final.
- **Fix:** The group was marked as healthy with `terraform untaint`, and `terraform apply` was run again. The role remains in the account.
- **Outcome:** The missing parts were created without replacing the running server.

## 15. Rare, very slow answers came from the language model

**Date:** 2027-01-01 | **Phase:** Track B, load test

- **Issue:** Under load, a few answers took 30 s or much longer, and some questions failed. Neither the application nor the load balancer reported an error.
- **Root cause:** A log of the time of each step showed that the slow part was not the search. The model on Amazon Bedrock normally replied in 0.7 s, but rarely stayed silent for up to three minutes. The application waited up to 180 s, although CloudFront ends a request after 60 s.
- **Fix:** After 15 s of silence, the request is stopped and sent once more.
- **Outcome:** 32 of 33 repeated requests succeeded. Failures fell from 16 of 2,791 questions to 1 of 2,849, and the slowest answer from 181.9 s to 34.4 s. Measuring each step found in one run what the total time had not shown.
