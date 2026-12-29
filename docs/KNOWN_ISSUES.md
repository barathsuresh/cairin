# Known Issues

Limitations that have been accepted for now, with the condition for addressing each one. When an issue is resolved, move it to the last section with the date and the outcome.

## Open

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 1 | Long code blocks are split between chunks. This affects 1,479 of 14,800 chunks (10.0%). | An answer may quote incomplete code, and a source card may show a partial block. | No answer was affected in Phase 5. Check again with the full corpus in Phase 6. | Phase 2 |
| 3 | When a large table is split, only the first chunk contains the column headings. | Later rows may be hard to interpret. | No answer was affected in Phase 5. Check again with the full corpus in Phase 6. | Phase 2 |
| 4 | Some chunks are very short: 672 of 14,800 (4.5%) have fewer than 50 tokens. | They can take the place of a more useful passage. This was reopened because 2 of the 180 results in the Phase 5 evaluation were short; no answer cited them. | Phase 6: check again with the full corpus. Merge short sections if they displace correct results. | Phase 2 |
| 5 | The citation check confirms that a source exists, not that it supports the claim. It also does not detect a single uncited sentence in an answer that has other citations. | An answer can cite a real source that does not support it. With the current settings, manual review found 2 wrong answers to 24 answerable questions (see `RESULTS.md`). | Phase 6: consider a warning when an answer contains exact names or numbers that no cited passage contains. In the evaluation, this check found the one answer that was written from memory and raised no false alarms. | Phase 0 |
| 6 | The terms of the AWS documentation site have not been reviewed. | Public use of the downloaded content may be restricted. | Review before any public deployment of the `cloud` branch. | Phase 0 |
| 7 | The FSx corpus covers only Windows File Server, not Lustre, ONTAP, or OpenZFS. | Questions about the other file systems cannot be answered. | Phase 6: decide whether to add these guides. | Phase 0 |
| 9 | The test set has 30 questions and covers only the S3 and IAM guides. Many of the newer questions use wording close to the documents. | One question changes the hit rate by four percentage points, and scores may be optimistic. | Phase 6: add questions for the other guides, with wording that differs from the documents. | Phase 3 |
| 10 | The list of ignored common words is English only. | Exact-word search is less precise for questions in other languages. The embedding model is also English only. | Review if documents in another language are added. | Phase 3 |
| 11 | The backend must be restarted after documents are ingested. Updating the vector store from one process while another has it open is not supported by Chroma. | Answers may miss new documents or refer to deleted ones until the restart. | Review on the `cloud` branch, where the vector store may be a separate service. | Phase 4 |
| 12 | Answers appear only when they are complete. | The user waits about 5 to 13 seconds with the local model. | Phase 6: consider streaming. The citation check needs the complete text, so it would run at the end. | Phase 4 |
| 13 | The guide filter uses only the guide name, so guides with the same name in two tiers cannot be selected separately. | None at present, because all current names are unique. | Use unique folder names when documents are added. | Phase 4 |
| 14 | The API has no login or request limit. It accepts connections only from the same computer. | It must not be exposed to a network as it is. | Add access control on the `cloud` branch before deployment. | Phase 4 |
| 15 | The search misses the right section for 2 of 24 questions: the HTTPS policy limited to the IAM guide, and the comparison of SSE-KMS with SSE-S3. | The answer is declined or built from related passages. | Phase 6: test reranking. The second section is at position 17 and could be recovered; the first is not among the first 20. | Phase 5 |
| 16 | The model sometimes answers a narrower question than the one asked, using a passage about a related feature. | Two of six questions that should have been declined received an answer, for example the limit for S3 Object Lambda instead of the limit for Lambda. | Phase 6: check again after the missing guides are indexed. Compare a stronger model if it remains. | Phase 5 |

The count for issue 1 comes from the S3 and IAM guides (see `RESULTS.md`).

## Resolved

| # | Issue | Outcome | Resolved |
|---|---|---|---|
| 2 | Some chunks repeat the text of another chunk: 298 of 14,800 (2.0%). | Results with identical text are merged into one before the best six are chosen. | Phase 3, 2026-12-28 |
| 8 | The instruction that the embedding model's authors suggest before each query was not used. | Adopted. On 24 questions it raised the hybrid MRR from 0.772 to 0.800 and recall from 0.662 to 0.697. | Phase 5, 2026-12-28 |
