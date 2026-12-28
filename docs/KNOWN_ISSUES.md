# Known Issues

Limitations that have been accepted for now, with the condition for addressing each one. When an issue is resolved, move it to the last section with the date and the outcome.

## Open

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 1 | Long code blocks are split between chunks. This affects 1,479 of 14,800 chunks (10.0%). | An answer may quote incomplete code, and a source card may show a partial block. | Review after the Phase 5 evaluation. Treat code blocks as single units if answers are affected. | Phase 2 |
| 3 | When a large table is split, only the first chunk contains the column headings. | Later rows may be hard to interpret. | Review after the Phase 5 evaluation. Repeat the heading row if answers are affected. | Phase 2 |
| 5 | The citation check confirms that a source exists, not that it supports the claim. | An answer can cite a real but irrelevant source. | Phase 5: measure citation quality in the evaluation. | Phase 0 |
| 6 | The terms of the AWS documentation site have not been reviewed. | Public use of the downloaded content may be restricted. | Review before any public deployment of the `cloud` branch. | Phase 0 |
| 7 | The FSx corpus covers only Windows File Server, not Lustre, ONTAP, or OpenZFS. | Questions about the other file systems cannot be answered. | Phase 6: decide whether to add these guides. | Phase 0 |
| 8 | The embedding model's authors suggest an instruction before each query. It is not used yet. In the first check it raised the hybrid MRR from 0.703 to 0.820, but on only ten questions. | Correct results may rank lower than they could. | Phase 5: test it on the full question set, and adopt it if the gain holds. | Phase 3 |
| 9 | The test set has only ten questions, and part of its answer key was extended after seeing results. | Scores are unstable and may be optimistic. | Phase 5: grow the set to 20–30 questions, with answers fixed before scoring. | Phase 3 |
| 10 | The list of ignored common words is English only. | Exact-word search is less precise for questions in other languages. The embedding model is also English only. | Review if documents in another language are added. | Phase 3 |

The count for issue 1 comes from the S3 and IAM guides (see `RESULTS.md`).

## Resolved

| # | Issue | Outcome | Resolved |
|---|---|---|---|
| 2 | Some chunks repeat the text of another chunk: 298 of 14,800 (2.0%). | Results with identical text are merged into one before the best six are chosen. | Phase 3, 2026-12-28 |
| 4 | Some chunks are very short: 672 of 14,800 (4.5%) have fewer than 50 tokens. | None appeared in the 60 results of the first ten questions, so no change was made. Reopen if they appear in the Phase 5 evaluation. | Phase 3, 2026-12-28 |
