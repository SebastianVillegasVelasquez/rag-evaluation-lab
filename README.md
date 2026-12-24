# RAG System

Answers questions about technical documents, and **measures how well it does it**.

It compares eight ways of cutting the documents with the same questions, and shows
what works, what does not and why.

> **Work in progress.** The retrieval and its measurement work from the command
> line. Generated answers, the web interface and the laboratory come next: see
> [the specification](docs/spec.md).

## How it works

1. The documents are cut into chunks. Each one keeps its position in the original.
2. A small model turns each chunk into a vector, stored in PostgreSQL with pgvector.
3. A question finds the 20 closest chunks.
4. A second model reads the question with each candidate and reorders them. The best
   three are kept.

The documents are 24 pages of the PostgreSQL 19 manual.

## Results

Retrieval only, on 2026-12-24, with 30 questions that the documents answer.

- **hit@3:** share of questions with a relevant chunk among the first three.
- **MRR:** 1 when the relevant chunk is always the first, lower the further it is.

| Configuration | hit@3, search | hit@3, reranked | MRR, search | MRR, reranked |
|---|---|---|---|---|
| fixed-256 | 0.40 | 0.47 | 0.37 | 0.35 |
| fixed-512 | 0.53 | 0.57 | 0.37 | 0.47 |
| fixed-1024 | 0.53 | 0.63 | 0.46 | 0.57 |
| sentence-256 | 0.53 | 0.60 | 0.40 | 0.44 |
| sentence-512 | 0.40 | 0.53 | 0.37 | 0.47 |
| sentence-1024 | 0.53 | 0.60 | 0.45 | 0.48 |
| recursive-256 | 0.40 | 0.53 | 0.35 | 0.45 |
| **recursive-512** | **0.60** | **0.73** | **0.53** | **0.60** |

What they say:

- Keeping paragraphs together with room for 512 characters gives the best result, and
  reranking improves hit@3 in every configuration.
- **It is not good enough yet.** The best one misses 8 of 30 questions. Six
  questions fail in all the configurations, such as "which index finds an element
  inside an array?", where the manual says "component values".
- The score of the reranker does not separate the questions without an answer: some
  of them score higher than others that do have one. A simple threshold will not be
  enough to say "I don't know".

How far to trust them: with 30 questions, one more hit is 0.03, so small differences
mean nothing. Longer chunks also have an advantage, because they contain more text.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker. The first run downloads two
models, about 220 MB, and indexing everything takes several minutes without a GPU.

```sh
docker compose up -d --wait
cd api
uv run rag ingest
uv run rag evaluate
uv run rag search "Can a hash index speed up a range query?"
```

To use a single configuration, add its name: `uv run rag ingest recursive-512`.

### Tests

```sh
cd api
uv run ruff check .
uv run pytest                          # needs the database
uv run pytest -m "not integration"     # does not
```

## Decisions

- **The evidence is a position in the document, not a chunk.** Every configuration
  makes different chunks, so this is what allows comparing them with the same
  questions.
- **Exact search, without a vector index.** With a few thousand chunks it is fast
  enough, and an approximate index would add its own errors to the comparison.
- **Small local models.** `bge-small-en-v1.5` and `ms-marco-MiniLM-L6-v2` run on a
  laptop at no cost, so anyone can repeat the results.
- **A fingerprint per document.** It includes the chunks and the model, so changing
  a document, the way of cutting it or the model indexes again only what is needed.

## Documents

The pages of the PostgreSQL manual keep [their own licence](corpus/LICENSE).
