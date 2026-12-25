# RAG System

Answers questions about technical documents, and **measures how well it does it**.

It compares eight ways of cutting the documents with the same questions.

> **Work in progress.** The search, the page to ask questions and the laboratory
> work. The answers have not been measured with a real model yet. The operation of the
> index comes next: see [the specification](docs/spec.md).

## How it works

1. **Cut.** The documents are cut into chunks that keep their original position.
2. **Embed.** A local model turns every chunk into a vector, stored in PostgreSQL
   with pgvector.
3. **Search.** A question finds the 5 closest chunks.
4. **Rerank.** A second local model reads the question with each of them, and keeps
   the best 3.
5. **Answer.** A language model hosted by Groq answers using only those 3 chunks, and
   cites the one that supports each sentence. The answer is sent as it is written.

The documents are 24 pages of the PostgreSQL 19 manual.

## Results

Search only, measured on 2026-12-24 with 30 questions.

- **hit@k:** share of questions with a relevant chunk among the first k.
- **MRR:** 1 if the relevant chunk is always the first, and lower the further it is.

| Configuration | Search: hit@1 | hit@5 | MRR | Rerank: hit@1 | hit@3 | MRR |
|---|---|---|---|---|---|---|
| recursive-256-20 (production) | 0.33 | 0.47 | 0.38 | 0.37 | 0.47 | 0.41 |
| simple-512-30 | 0.33 | 0.70 | 0.48 | 0.53 | 0.70 | 0.61 |
| simple-512-50 | 0.33 | 0.70 | 0.49 | 0.53 | 0.70 | 0.61 |
| simple-512-70 | 0.33 | 0.70 | 0.48 | 0.53 | 0.70 | 0.61 |
| sentence-512-30 | 0.33 | 0.63 | 0.45 | 0.47 | 0.63 | 0.54 |
| sentence-512-50 | 0.33 | 0.63 | 0.45 | 0.47 | 0.63 | 0.54 |
| sentence-512-70 | 0.33 | 0.63 | 0.45 | 0.47 | 0.60 | 0.52 |
| recursive-4000-200 | 0.43 | 0.90 | 0.59 | 0.73 | 0.90 | 0.79 |

- The production configuration has the lowest results.
- Reranking raises hit@1 and MRR in every configuration.
- The overlap makes almost no difference.
- The size does, but the comparison favours long chunks: three of 4000 characters
  contain far more text than three of 256, and cost more when a language model has
  to read them.
- With 30 questions, one more hit is 0.03. Small differences mean nothing.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker. The first run downloads the
two models, about 2.7 GB.

```sh
docker compose up -d --wait
cd api
uv run rag ingest
uv run rag search "Can a hash index speed up a range query?"
uv run rag evaluate
```

These commands use the production configuration. To use another one:
`uv run rag --configuration simple-512-50 ingest`.

### Ask questions

The API needs a key of [Groq](https://console.groq.com). Copy `.env.example` to `.env`, fill
it in, and run:

```sh
cd api
uv run uvicorn --factory rag_system.api:create_app
```

It takes about a minute to load the models. Its documentation is at
<http://localhost:8000/api/v1/docs>.

In another terminal, run the web, which needs Node.js 24 and [pnpm](https://pnpm.io),
and open <http://localhost:5173>:

```sh
cd web
pnpm install
pnpm dev
```

### Update the index from the API

`rag ingest` does it from the command line. The API does the same in the background:
it keeps a queue of jobs that can be followed, cancelled and retried in the Ingest page.
It asks for the operator key, which is `RAG_OPERATOR_KEY` in `.env`.

- Only new or modified documents are embedded.
- A document that fails does not stop the rest, and the job says why it failed.
- Two processes never change the index at the same time.

### Try a document before indexing it

The Ingest page accepts one `.md`, `.docx` or `.pdf` file of up to 20 MB. It shows how each
configuration cuts it and searches only in it. Nothing is indexed until the operator
confirms it, and what is not confirmed expires after 24 hours. A scanned PDF has no text,
so it is rejected.

### Watch the system

The Overview page also needs the operator key. It shows the queries, their latency, the last
evaluation and the health of the index, which compares it with the documents and counts:

- chunks whose document no longer exists,
- chunks with repeated text,
- documents modified after they were indexed, or not indexed at all,
- chunks created with another embedding model.

### Measure the answers

`rag evaluate` only measures the search. An evaluation also answers the 30 questions, and
the same language model judges the answers with [RAGAS](https://docs.ragas.io). The operator
starts it in the Lab, for one or more configurations, and can cancel it or complete what is
missing. The command line does the same:

```sh
cd api
uv run rag evaluate-answers --limit 3    # a quick try
uv run rag evaluate-answers              # about 300 calls to the model
```

It uses the key of the previous section, and a model that accepts `reasoning_effort`.
Every answer is stored when it is scored. If the quota runs out, repeat the command with
`--resume` and the number of the evaluation. The results are at
<http://localhost:5173/lab>.

### Tests

```sh
cd api
uv run ruff check .
uv run pytest                          # needs the database
uv run pytest -m "not integration"     # does not
```

```sh
cd web
pnpm lint
pnpm test
pnpm build
```

## Reading the code

The API is in [`api/src/rag_system`](api/src/rag_system), in the order in which a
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
| `verdict.py` | Compares the scores with their thresholds |
| `evaluation_store.py` | Stores the evaluations |
| `lab.py` | The part of the API that shows the evaluations |
| `cli.py` | The `rag` command |

The page to ask questions is in [`web/src/ask`](web/src/ask):

| Module | What it does |
|---|---|
| `AskPage.tsx` | Puts the parts of the page together |
| `useConversation.ts` | Sends a question and receives its answer |
| `conversation.ts` | Decides how each event changes what is shown |
| `citations.ts` | Finds which sentences cite a fragment |

The laboratory is in [`web/src/lab`](web/src/lab):

| Module | What it does |
|---|---|
| `LabPage.tsx` | Puts the parts of the page together |
| `evaluations.ts` | Decides which evaluations are shown and compared |
| `ConfigurationTable.tsx` | Compares the configurations with the thresholds |
| `History.tsx` | Draws how the scores changed |
| `WorstAnswers.tsx` | Shows the worst answers with their context |

The web generates its types from [the contract of the API](api/openapi.json). After
changing the API, run `uv run python -m rag_system.export_openapi` in `api` and
`pnpm generate-types` in `web`.

## Decisions

- **The evidence is a position in the document, not a chunk.** Every configuration
  makes different chunks, and this allows comparing them with the same questions.
- **Every configuration has its own table**, so they can be used side by side.
- **The questions are not stored.** Only the date, the latency, the number of chunks
  and whether the query was answered, failed or was cancelled by the visitor.
- **Local models.** Embedding and reranking are free and do not depend on a service.

## Documents

The pages of the PostgreSQL manual keep [their own licence](corpus/LICENSE).
