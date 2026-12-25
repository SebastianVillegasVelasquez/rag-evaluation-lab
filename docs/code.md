# Reading the code

The API is in [`api/src/rag_system`](../api/src/rag_system), in the order in which a
document and a question go through it:

| Module | What it does |
|---|---|
| `documents.py` | Reads the documents |
| `chunking.py` | Defines the eight configurations |
| `models.py` | Loads the embedding model and the reranker |
| `database.py` | Creates the tables |
| `repository.py` | Stores and searches the chunks |
| `ingestion.py` | Indexes only what is new or modified |
| `retrieval.py` | Searches and reranks |
| `prompt.py` | Defines the instructions for the language model |
| `events.py` | Defines what the API sends while it answers |
| `answering.py` | Generates the answer |
| `query_log.py` | Stores how every query went |
| `api.py` | The HTTP API |
| `golden_set.py` | Reads the questions and locates their evidence |
| `metrics.py` | Computes hit@k and MRR |
| `retrieval_evaluation.py` | Runs every question through the search and the reranker |
| `answer_evaluation.py` | Answers every question and has the answer judged |
| `judge.py` | Scores an answer with RAGAS |
| `range_judge.py` | Scores the context with the position of the chunks |
| `verdict.py` | Compares the scores with their thresholds |
| `evaluation_store.py` | Stores the evaluations |
| `lab.py` | The part of the API that shows the evaluations |
| `cli.py` | The `rag` command |

The operation of the index is in the same folder:

| Module | What it does |
|---|---|
| `job_store.py` | Keeps the jobs that wait for their turn |
| `job_runner.py` | Runs them one at a time |
| `ingestion_job.py` | Indexes the folder, document by document |
| `evaluation_job.py` | Evaluates the answers in the background |
| `index_health.py` | Compares the index with the folder |
| `usage.py` | Summarizes the queries of the visitors |
| `drafts.py`, `draft_review.py` | Keep and try a document before it is indexed |
| `operation.py`, `uploads.py`, `evaluation_requests.py`, `overview.py` | The parts of the API for the operator |
| `record_landing.py` | Records the results that the landing shows |

The page to ask questions is in [`web/src/ask`](../web/src/ask):

| Module | What it does |
|---|---|
| `AskPage.tsx` | Puts the parts of the page together |
| `useConversation.ts` | Sends a question and receives its answer |
| `conversation.ts` | Decides how each event changes what is shown |
| `citations.ts` | Finds which sentences cite a fragment |

The laboratory is in [`web/src/lab`](../web/src/lab):

| Module | What it does |
|---|---|
| `LabPage.tsx` | Puts the parts of the page together |
| `evaluations.ts` | Decides which evaluations are shown and compared |
| `ConfigurationTable.tsx` | Compares the configurations with the thresholds |
| `JudgeComparison.tsx` | Compares the two judges of the context |
| `History.tsx` | Draws how the scores changed |
| `WorstAnswers.tsx` | Shows the worst answers with their context |

The web generates its types from [the contract of the API](../api/openapi.json). After
changing the API, run `uv run python -m rag_system.export_openapi` in `api` and
`pnpm generate-types` in `web`.
