# Known Issues

Limitations that have been accepted for now, with the condition for addressing each one. When an issue is resolved, move it to the last section with the date and the outcome.

## Open

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 1 | Long code blocks are split between chunks. This affects 12,550 of 136,527 chunks (9.2%). | An answer may quote incomplete code, and a source card may show a partial block. | One reviewed policy example was incomplete, because its explanation and its code are in separate chunks. Consider keeping short code blocks with the text before them. | Phase 2 |
| 3 | When a large table is split, only the first chunk contains the column headings. | Later rows may be hard to interpret. | No reviewed answer was affected in Phases 5 and 6. Repeat the headings in each chunk if one is. | Phase 2 |
| 4 | Some chunks are very short: 7,174 of 136,527 (5.3%) have fewer than 50 tokens. | They can take the place of a more useful passage. | Their effect was not measured separately on the full corpus. Merge short sections if they displace correct results. | Phase 2 |
| 5 | The citation check confirms that a source exists, not that it supports the claim. A separate check warns about names and numbers that are missing from the cited passages, but it cannot detect wrong reasoning. | An answer can cite a real source and still be wrong. Manual review found 6 such answers to 52 questions; the warning covered 1 of them. | Readers should open the cited passage. The review found none with `gemma4:31b` and 12 passages (see `RESULTS.md`). Use a model of that quality for the deployment. | Phase 0 |
| 6 | The terms of the AWS documentation site have not been reviewed. | Public use of the downloaded content may be restricted. | Review before any public deployment of the `cloud` branch. | Phase 0 |
| 7 | The FSx corpus covers only Windows File Server, not Lustre, ONTAP, or OpenZFS. | Questions about the other file systems cannot be answered. | Not added in Phase 6, to keep the evaluated corpus fixed. Add the guides if these questions matter. | Phase 0 |
| 9 | Every guide now has at least two questions, but 128 questions remain few for 33 guides and 16,191 pages. One accepted section for the CloudTrail question in `golden.jsonl` describes a different feature. | A weakness in one guide can remain unnoticed. | Correct the key and add questions the next time that the corpus changes. | Phase 3 |
| 10 | The list of ignored common words is English only. | Exact-word search is less precise for questions in other languages. The embedding model is also English only. | Review if documents in another language are added. | Phase 3 |
| 11 | The backend must be restarted after documents are ingested. Updating the vector store from one process while another has it open is not supported by Chroma. | Answers may miss new documents or refer to deleted ones until the restart. | Review on the `cloud` branch, where the vector store may be a separate service. | Phase 4 |
| 12 | Answers appear only when they are complete. | The user waits about five seconds with the local model, and longer when memory is short. | Streaming was not added, because the citation check needs the complete text. Reconsider it if a slower model is used. | Phase 4 |
| 13 | The guide filter uses only the guide name, so guides with the same name in two tiers cannot be selected separately. | None at present, because all current names are unique. | Use unique folder names when documents are added. | Phase 4 |
| 14 | The API has no login or request limit. It accepts connections only from the same computer. | It must not be exposed to a network as it is. | Add access control on the `cloud` branch before deployment. | Phase 4 |
| 15 | The search misses an expected section for 7 of 52 questions, among them the API Gateway timeout and the comparison of SSE-KMS with SSE-S3. | The answer is declined or built from related passages. | Reranking reduced this from 9 to 7. Sending 12 passages instead of 6 reduces this to 2, but needs a model with a larger context (decision 12). The coverage set found two more misses: making an FSx file system smaller, and the API Gateway payload limit. Supplying more candidates to the reranker did not help. Compare a larger embedding model. | Phase 5 |
| 16 | The model sometimes answers a different question from the one asked, using a passage about a related feature. | One of eight questions that should have been declined received an answer: steps for the CloudWatch agent instead of the creation of a Google Kubernetes Engine cluster. | `gemma4:31b` declined all eight. Use a model of that quality for the deployment. | Phase 5 |
| 17 | Follow-up questions are evaluated with only five examples, and a rewrite can be wrong. | A wrong rewrite searches for the wrong thing. The chat UI displays the rewritten question, so that the user can notice it. | All five were rewritten correctly. Add examples if problems appear. | Phase 6 |
| 18 | The language model, both search models, and the index together nearly fill 16 GB of memory. | When other programs also need memory, the computer uses its disk instead, and answers become slower. | Close other programs, or use a hosted model. | Phase 6 |
| 19 | The project cannot be installed with Python 3.15, because `onnxruntime`, which Chroma requires, does not support it yet. | `uv sync` fails when it selects Python 3.15. | Use `uv sync --python 3.14`. Remove this entry when a compatible version is released. | Phase 6 |
| 20 | Headings that are underlined with `===` or `---` are not recognized, only those that begin with `#`. | Such a document is indexed without breadcrumbs, so its sections are harder to find and to cite. | None in the current corpus is known to be affected. Support this form when documents that use it are added. | After Phase 6 |
| 21 | Without a GPU, a search takes over a second, nearly all of it for reranking. PyTorch must not start more threads than there are processors, so the container sets three. | With 12 threads on 2.3 processors, a search took 5 seconds. AWS Lambda may be slower than the local container. | Measure on Lambda. Change `OMP_NUM_THREADS` together with the memory size, which decides the number of processors there. | Track B, step 1 |
| 23 | The budget only sends emails, counts only resources with the `project` tag, and relies on cost data that AWS updates with a delay. | Costs can pass the limit before the alert, and a charge without the tag is not counted. | The two budgets for the whole account also send alerts. Compare the first bill with the budget. | Track B, step 2 |
| 25 | The Terraform state exists only on the development computer. | If it is lost, Terraform no longer knows which resources it created. | Back it up, or move it to S3 when more resources exist. | Track B, step 2 |

The counts come from the full Tier 1 and Tier 2 corpus (see `RESULTS.md`).

## Resolved

| # | Issue | Outcome | Resolved |
|---|---|---|---|
| 2 | Some chunks repeat the text of another chunk: 298 of 14,800 (2.0%). | Results with identical text are merged into one before the best six are chosen. | Phase 3, 2026-12-28 |
| 8 | The instruction that the embedding model's authors suggest before each query was not used. | Adopted. On 24 questions it raised the hybrid MRR from 0.772 to 0.800 and recall from 0.662 to 0.697. | Phase 5, 2026-12-28 |
| 22 | The image build downloaded the current version of both search models. | The build now stops if a model differs from the version that was tested with the index. | Track B, step 4, 2026-12-31 |
| 24 | The AWS account can run only 10 Lambda functions at the same time. | No longer relevant, because Lambda is not used (decision 16). | Track B, step 4, 2027-01-01 |
| 26 | The first answer after a pause took 44 s on AWS Lambda. | The Lambda deployment was removed (decision 16). | Track B, step 4, 2027-01-01 |
| 27 | Later answers took 5 to 8 s on AWS Lambda, mostly for reranking. | The Lambda deployment was removed (decision 16). The speed on EC2 must still be measured. | Track B, step 4, 2027-01-01 |
