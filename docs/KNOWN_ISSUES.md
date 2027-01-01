# Known Issues

Limitations that have been accepted for now, with the condition for addressing each one. When an issue is resolved, move it to the last section with the date and the outcome.

## Open

The counts come from the full Tier 1 and Tier 2 corpus (see `RESULTS.md`).

### Documents and search

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 1 | Long code blocks are split between chunks. This affects 12,550 of 136,527 chunks (9.2%). | An answer may quote incomplete code, and a source card may show a partial block. | One reviewed policy example was incomplete, because its explanation and its code are in separate chunks. Consider keeping short code blocks with the text before them. | Phase 2 |
| 3 | When a large table is split, only the first chunk contains the column headings. | Later rows may be hard to interpret. | No reviewed answer was affected in Phases 5 and 6. Repeat the headings in each chunk if one is. | Phase 2 |
| 4 | Some chunks are very short: 7,174 of 136,527 (5.3%) have fewer than 50 tokens. | They can take the place of a more useful passage. | Their effect was not measured separately on the full corpus. Merge short sections if they displace correct results. | Phase 2 |
| 7 | The FSx corpus covers only Windows File Server, not Lustre, ONTAP, or OpenZFS. | Questions about the other file systems cannot be answered. | Not added in Phase 6, to keep the evaluated corpus fixed. Add the guides if these questions matter. | Phase 0 |
| 10 | The list of ignored common words is English only. | Exact-word search is less precise for questions in other languages. The embedding model is also English only. | Review if documents in another language are added. | Phase 3 |
| 13 | The guide filter uses only the guide name, so guides with the same name in two tiers cannot be selected separately. | None at present, because all current names are unique. | Use unique folder names when documents are added. | Phase 4 |
| 15 | The search misses an expected section for 7 of 52 questions, among them the API Gateway timeout and the comparison of SSE-KMS with SSE-S3. | The answer is declined or built from related passages. | Reranking reduced this from 9 to 7. Sending 12 passages instead of 6 reduces this to 2, but needs a model with a larger context (decision 12). The coverage set found two more misses: making an FSx file system smaller, and the API Gateway payload limit. Supplying more candidates to the reranker did not help. Compare a larger embedding model. | Phase 5 |
| 20 | Headings that are underlined with `===` or `---` are not recognized, only those that begin with `#`. | Such a document is indexed without breadcrumbs, so its sections are harder to find and to cite. | None in the current corpus is known to be affected. Support this form when documents that use it are added. | After Phase 6 |

### Answers and evaluation

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 5 | The citation check confirms that a source exists, not that it supports the claim. A separate check warns about names and numbers that are missing from the cited passages, but it cannot detect wrong reasoning. | An answer can cite a real source and still be wrong. Manual review found 6 such answers to 52 questions; the warning covered 1 of them. | Readers should open the cited passage. The review found none with `gemma4:31b` and 12 passages (see `RESULTS.md`). Use a model of that quality for the deployment. | Phase 0 |
| 9 | Every guide now has at least two questions, but 128 questions remain few for 33 guides and 16,191 pages. One accepted section for the CloudTrail question in `golden.jsonl` describes a different feature. | A weakness in one guide can remain unnoticed. | Correct the key and add questions the next time that the corpus changes. | Phase 3 |
| 12 | Answers appear only when they are complete. | The user waits about five seconds with the local model, and longer when memory is short. | Streaming was not added, because the citation check needs the complete text. Reconsider it if a slower model is used. | Phase 4 |
| 16 | The model sometimes answers a different question from the one asked, using a passage about a related feature. | One of eight questions that should have been declined received an answer: steps for the CloudWatch agent instead of the creation of a Google Kubernetes Engine cluster. | `gemma4:31b` declined all eight. Use a model of that quality for the deployment. | Phase 5 |
| 17 | Follow-up questions are evaluated with only five examples, and a rewrite can be wrong. | A wrong rewrite searches for the wrong thing. The chat UI displays the rewritten question, so that the user can notice it. | All five were rewritten correctly. Add examples if problems appear. | Phase 6 |
| 28 | For a question about the price of one instance class, the model sometimes says that the price is missing and adds the price of another class, instead of declining. This happened in 5 of 5 attempts with PostgreSQL, and in 1 of 5 with the local index. | The answer is honest, but the evaluation counts it as wrong, and a hasty reader could use the wrong price. | In both evaluations on AWS of 2027-01-01 with the faster reranking, all such questions were declined correctly. Continue to watch for it. Adjust the prompt if it happens with other questions. | Track B, PostgreSQL |
| 35 | If a hosted model stays silent for both requests, the question fails. | With a limit of 15 s, the user sees an error after at least 30 s and must ask again. This happened once in 2,849 questions. | Accepted. Compare another model or provider if it becomes more frequent. | Track B, load test |

### Local operation

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 11 | The backend must be restarted after documents are ingested. Updating the vector store from one process while another has it open is not supported by Chroma. | Answers may miss new documents or refer to deleted ones until the restart. | This concerns only the local index. `cairin publish` replaces the index in PostgreSQL in one transaction. | Phase 4 |
| 14 | The API has no login or request limit. It accepts connections only from the same computer. | It must not be exposed to a network as it is. | For the application on AWS, this was accepted (issue 30). | Phase 4 |
| 18 | The language model, both search models, and the index together nearly fill 16 GB of memory. | When other programs also need memory, the computer uses its disk instead, and answers become slower. | Close other programs, or use a hosted model. | Phase 6 |
| 19 | The project cannot be installed with Python 3.15, because `onnxruntime`, which Chroma requires, does not support it yet. | `uv sync` fails when it selects Python 3.15. | Use `uv sync --python 3.14`. Remove this entry when a compatible version is released. | Phase 6 |
| 21 | Without a GPU, a search takes over a second, nearly all of it for reranking. PyTorch must not start more threads than there are processors, so the container sets three. | With 12 threads on 2.3 processors, a search took 5 seconds. On AWS Lambda, later answers took 5 to 8 s. | Lambda is no longer used (decision 16). Change `OMP_NUM_THREADS` together with the number of processors. See issue 33 for a faster model. | Track B, step 1 |

### Deployment on AWS

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 23 | The budget only sends emails, counts only resources with the `project` tag, and relies on cost data that AWS updates with a delay. | Costs can pass the limit before the alert, and a charge without the tag is not counted. | The two budgets for the whole account also send alerts. Compare the first bill with the budget. | Track B, step 2 |
| 25 | The Terraform state exists only on the development computer. | If it is lost, Terraform no longer knows which resources it created. | Back it up, or move it to S3 when more resources exist. | Track B, step 2 |
| 29 | The servers stop by themselves after four hours, but the database and the load balancer do not. | A forgotten application costs about 2.20 US dollars a day. | Always run `make down`. The budget sends an email at 80% of its limit. | Track B, part B |
| 30 | The application on AWS has no login, and everyone who knows its address can use it. Inside the private network, CloudFront and the load balancer use HTTP. | Strangers could cause costs for Amazon Bedrock while the application exists. | Accepted by the owner, because it exists only for short periods. Add a login or a request limit before it runs permanently. | Track B, part B |
| 31 | If a server fails suddenly, the load balancer sends questions to it for up to about 20 s. | Six of 195 questions failed in the test. The user sees an error and must ask again. | Shorten the health check, or repeat a failed question once in the chat page. | Track B, load test |
| 33 | A server searches for one question at a time. | One server answers about 65 questions a minute, and 20 people then wait 16 s. New servers need several minutes, so a short rush is not absorbed. | Reranking now takes 0.54 s instead of 1 to 2 s (decision 18). Allow several searches at once if one server must handle more people. | Track B, load test |
| 36 | The scaling target was raised from 15 to 30 questions a minute for each server, because reranking became faster. The new value has not been tested on AWS. | Servers may be added later than in the recorded tests, so people may wait longer when a rush begins. | Repeat the load test at the next deployment. | Track B, load test |

### Legal

| # | Issue | Impact | Planned action | Found |
|---|---|---|---|---|
| 6 | The terms of the AWS documentation site have not been reviewed. | Public use of the downloaded content may be restricted. The test deployment of 2027-01-01 was reachable from the internet for a short period without this review. | Review before the address is shared or the application runs permanently. | Phase 0 |

## Resolved

| # | Issue | Outcome | Resolved |
|---|---|---|---|
| 2 | Some chunks repeat the text of another chunk: 298 of 14,800 (2.0%). | Results with identical text are merged into one before the best six are chosen. | Phase 3, 2026-12-28 |
| 8 | The instruction that the embedding model's authors suggest before each query was not used. | Adopted. On 24 questions it raised the hybrid MRR from 0.772 to 0.800 and recall from 0.662 to 0.697. | Phase 5, 2026-12-28 |
| 22 | The image build downloaded the current version of both search models. | The build now stops if a model differs from the version that was tested with the index. | Track B, step 4, 2026-12-31 |
| 24 | The AWS account can run only 10 Lambda functions at the same time. | No longer relevant, because Lambda is not used (decision 16). | Track B, step 4, 2027-01-01 |
| 26 | The first answer after a pause took 44 s on AWS Lambda. | The Lambda deployment was removed (decision 16). | Track B, step 4, 2027-01-01 |
| 27 | Later answers took 5 to 8 s on AWS Lambda, mostly for reranking. | The Lambda deployment was removed (decision 16). On EC2, the median was 2.6 s for one person. | Track B, step 4, 2027-01-01 |
| 32 | Under load, a few answers took 30 to 55 s, and one of 749 failed. | The language model sometimes stayed silent for up to three minutes. It is now asked once more after 15 s (decision 19). Failures fell from 16 of 2,791 to 1 of 2,849. Issue 35 describes what remains. | Track B, load test, 2027-01-01 |
| 34 | The automatic reduction of the servers had not been observed. | Observed: AWS reduced eight servers to one. The first was removed 16 minutes after the last question. | Track B, load test, 2027-01-01 |
