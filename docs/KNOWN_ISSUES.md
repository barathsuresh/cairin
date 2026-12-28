# Known Issues

Limitations that have been accepted for now, with the condition for addressing each one. When an issue is resolved, move it to the last section with the date and the outcome.

## Open

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 1 | Long code blocks are split between chunks. This affects 1,479 of 14,800 chunks (10.0%). | An answer may quote incomplete code, and a source card may show a partial block. | Review after the Phase 5 evaluation. Treat code blocks as single units if answers are affected. | Phase 2 |
| 2 | Some chunks repeat the text of another chunk: 298 of 14,800 (2.0%). | Duplicates can take up several of the six result positions. | Phase 3: remove results with the same `content_hash`. | Phase 2 |
| 3 | When a large table is split, only the first chunk contains the column headings. | Later rows may be hard to interpret. | Review after the Phase 5 evaluation. Repeat the heading row if answers are affected. | Phase 2 |
| 4 | Some chunks are very short: 672 of 14,800 (4.5%) have fewer than 50 tokens, and many only introduce other content. | They may rank well without answering the question. | Phase 3: check the first test queries. Merge or drop short chunks if they displace useful results. | Phase 2 |
| 5 | The citation check confirms that a source exists, not that it supports the claim. | An answer can cite a real but irrelevant source. | Phase 5: measure citation quality in the evaluation. | Phase 0 |
| 6 | The terms of the AWS documentation site have not been reviewed. | Public use of the downloaded content may be restricted. | Review before any public deployment of the `cloud` branch. | Phase 0 |
| 7 | The FSx corpus covers only Windows File Server, not Lustre, ONTAP, or OpenZFS. | Questions about the other file systems cannot be answered. | Phase 6: decide whether to add these guides. | Phase 0 |

The counts for issues 1, 2, and 4 come from the S3 and IAM guides (see `RESULTS.md`).

## Resolved

None yet.
