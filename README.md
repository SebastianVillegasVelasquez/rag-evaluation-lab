# RAG System

Answers questions about technical documents, and **measures how well it does it**.

It compares eight ways of cutting the documents with the same questions.

> **Work in progress.** The search, its measurement and the API that answers work.
> The laboratory and the web interface come next: see
> [the specification](docs/spec.md).

## How it works

1. **Cut.** The documents are cut into chunks that keep their original position.
2. **Embed.** A local model turns every chunk into a vector, stored in PostgreSQL
   with pgvector.
3. **Search.** A question finds the 5 closest chunks.
4. **Rerank.** A second local model reads the question with each of them, and keeps
   the best 3.
5. **Answer.** A language model hosted by Groq answers using only those 3 chunks. The
   answer is sent as it is written.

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

### The API

It needs a key of [Groq](https://console.groq.com). Copy `.env.example` to `.env`, fill
it in, and run:

```sh
cd api
uv run uvicorn --factory rag_system.api:create_app
```

It takes about a minute to load the models. Then:

```sh
curl -N http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Can a hash index speed up a range query?"}'
```

The documentation of the API is at <http://localhost:8000/api/v1/docs>.

### Tests

```sh
cd api
uv run ruff check .
uv run pytest                          # needs the database
uv run pytest -m "not integration"     # does not
```

## Reading the code

Everything is in [`api/src/rag_system`](api/src/rag_system), in the order in which a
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
| `answering.py` | Generates the answer |
| `query_log.py` | Stores how every query went |
| `api.py` | The HTTP API |
| `golden_set.py` | Reads the questions and locates their evidence |
| `metrics.py` | Computes hit@k and MRR |
| `evaluation.py` | Runs every question through the search and the reranker |
| `cli.py` | The `rag` command |

## Decisions

- **The evidence is a position in the document, not a chunk.** Every configuration
  makes different chunks, and this allows comparing them with the same questions.
- **Every configuration has its own table**, so they can be used side by side.
- **The questions are not stored.** Only the date, the latency, the number of chunks
  and whether the query was answered, failed or was cancelled by the visitor.
- **Local models.** Embedding and reranking are free and do not depend on a service.

## Documents

The pages of the PostgreSQL manual keep [their own licence](corpus/LICENSE).
