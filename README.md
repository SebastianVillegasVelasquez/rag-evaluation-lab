<div align="center">

<img src="docs/assets/icon.svg" width="112" alt="RAG System icon: three highlighted fragments and a check mark">

# RAG System

**It answers questions about technical documents. Then it grades the answers.**

![Python](https://img.shields.io/badge/Python_3.13-0B1B36?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0B1B36?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-0B1B36?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-0B45C4?logo=react&logoColor=white)

<img src="docs/assets/demo.webp" alt="Demo: a question about PostgreSQL gets an answer with citations, and then the Lab, the Ingest page and the Overview">

<sub>The real system on one computer, with the waiting time shortened.</sub>

</div>

## The problem

A chatbot over your own documents always sounds convincing, also when it is wrong. After changing how the documents are cut, or the model that reads them, it is hard to say whether the answers are better or just different.

This project treats that as something to measure. It answers questions about the PostgreSQL 19 manual, and it has a laboratory that asks the same 30 questions to eight ways of cutting it.

## What it does

- **Answers with sources.** Each sentence cites the fragment of the manual that supports it.
- **Says when it does not know.** If the fragments do not have the answer, it does not make one up from memory.
- **Compares configurations.** Eight ways of cutting the documents, with the same questions and the same metrics.
- **Grades the answers.** A language model acts as judge, and fixed thresholds decide: pass, review or fail.
- **Compares two judges of the context.** A language model that reads it, or the position of each fragment, which gives the same score every time and spends no quota.
- **Shows the worst answers first**, with the context they were written from.
- **Keeps the index up to date.** Only new or modified documents are processed, in jobs that can be followed, cancelled and retried.
- **Tries a document before indexing it.** Markdown, Word or PDF: how it is cut, and what a search would find in it.
- **Checks its own index.** It counts what is missing, outdated, repeated or orphaned.

## Results

How many of the 30 questions find the passage with their answer. Measured on 25 December 2026, without any language model.

| Configuration | The passage reaches the model | It is the first one, before reranking | After reranking |
| --- | :---: | :---: | :---: |
| `recursive-4000-200` | 27 | 13 | 22 |
| `simple-512-30` | 21 | 10 | 16 |
| `simple-512-50` | 21 | 10 | 16 |
| `simple-512-70` | 21 | 10 | 16 |
| `sentence-512-30` | 19 | 10 | 14 |
| `sentence-512-50` | 19 | 10 | 14 |
| `sentence-512-70` | 18 | 10 | 14 |
| `recursive-256-20` (production) | 14 | 10 | 11 |

- **The configuration in production has the lowest result.** The passage reaches the model in 14 of 30 questions, and in 27 with the best one.
- **Reranking helps in all eight.** The right passage is the first one more often.
- **The overlap makes almost no difference. The size does**, but the comparison favours long fragments: three of 4,000 characters contain far more text than three of 256.
- With 30 questions, a small difference means nothing.

> [!NOTE]
> The answers have only been graded in a trial with 3 questions, which is not enough to publish a score. The laboratory is ready to do it with all of them.
>
> In that trial, the language model and the positions gave the same scores to the context: 0.17 of precision and 0.33 of recall. The positions needed 6 calls for each question, and the model 10.

## Screenshots

| Ask | Lab |
| :---: | :---: |
| <img src="docs/assets/screenshots/ask.png" width="420" alt="A question with its answer, its citations and the fragments used"> | <img src="docs/assets/screenshots/lab.png" width="420" alt="The eight configurations against the thresholds of the four metrics"> |
| **Ingest** | **Overview** |
| <img src="docs/assets/screenshots/ingest.png" width="420" alt="The last ingestion and the form to start another one"> | <img src="docs/assets/screenshots/overview.png" width="420" alt="Queries, latency, last evaluation and health of the index"> |

<sub>Real data. The scores in the Lab and the Overview come from the trial with 3 questions.</sub>

## Known limits

- **The answers can be wrong, even with a citation.** To "Can users keep reading a table while VACUUM FULL is running?", production has answered yes, and in German. The manual says no, and the right fragment was the first one the model received.
- **The judge is also a language model**, so it makes mistakes too. The positions do not, but they miss a passage that answers the question and is not in its list of quotes.
- **30 questions are few.** They show large differences between configurations, not small ones.
- **It runs on one computer.** Without a graphics card, reranking long fragments takes seconds.

## Principles

| Principle | In practice |
| --- | --- |
| No invented figures | A metric without data says so |
| Failures are shown | A configuration that does not pass is also a result |
| Readable code first | Short modules, clear names and no abstraction without a second use |
| Never colour alone | Every status has a shape and a word |
| Private questions | The text of the questions is not stored |

## Under the hood

```mermaid
flowchart LR
    D["Documents"] --> C["Split"] --> E["Embed"] --> DB[("PostgreSQL + pgvector")]
    Q["Question"] --> S["Search: 5 closest"]
    DB --> S
    S --> R["Rerank: best 3"] --> A["Answer with citations"]
    G["30 test questions"] --> Q
    A --> J["Judge: 4 metrics"] --> V["Verdict"]
```

- **Python** with **FastAPI** and **SQLAlchemy**
- **PostgreSQL** with **pgvector** for the fragments, the vectors and the queue of jobs
- **multilingual-e5-small** to search and **bge-reranker-v2-m3** to rerank, both local
- A model hosted by **Groq** to answer and to judge, with **RAGAS**
- **React** and **TypeScript**, with types generated from the contract of the API

### Decisions worth explaining

- **The evidence is a quote, not a fragment.** Every configuration makes different fragments. A quote of the manual stays in the same place, so all of them can be measured with the same questions.
- **Every configuration has its own table.** They are used side by side, and trying one does not affect the visitors.
- **The jobs live in PostgreSQL.** A lock chooses the process that runs them, so there is no other service to install.
- **An empty folder is an error.** Otherwise, a wrong path would look like a folder that was emptied, and would delete the index.
- **The context does not need a model to be judged.** A fragment is a range of its document, with a start and a length, and so is the quote with the answer. Comparing them is free, and can be checked by hand.
- **A judge that fails leaves a gap.** An answer without a score counts as missing, not as zero, and can be completed later.
- **The landing shows recorded results.** They come from a command, with their date, and the page works without the API.

## Getting started

You need [Docker](https://www.docker.com), [uv](https://docs.astral.sh/uv/), Node.js 24 and [pnpm](https://pnpm.io). The first run downloads the two local models, about 2.7 GB.

**1. The index.** From here you can already search, without any key.

```sh
docker compose up -d --wait
cd api
uv run rag ingest
uv run rag search "Can a hash index speed up a range query?"
```

**2. The API.** Copy `.env.example` to `.env` and add a key of [Groq](https://console.groq.com), a model that accepts `reasoning_effort`, and an operator key of your choice. It takes about a minute to start.

```sh
cd api
uv run uvicorn --factory rag_system.api:create_app
```

**3. The web**, at <http://localhost:5173>. Ingest, Overview and starting evaluations ask for the operator key.

```sh
cd web
pnpm install
pnpm dev
```

### Measure it

```sh
cd api
uv run rag evaluate                      # only the search, free
uv run rag evaluate-answers --limit 3    # a trial, about 30 calls to the model
uv run rag evaluate-answers              # about 300 calls
uv run rag evaluate-answers --context-judge ranges    # about 180 calls
```

These commands use the configuration in production. For another one: `uv run rag --configuration simple-512-50 ingest`.

### Check it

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

## Project documents

- [Specification](docs/spec.md): what it does and why
- [Using it](docs/usage.md): update the index, try a document, watch the system and measure the answers
- [Results of the search](docs/results.md), with every metric
- [Reading the code](docs/code.md): the modules, in the order in which a question goes through them
- [Contract of the API](api/openapi.json)
- [Test questions](eval/golden_set.toml)

## Roadmap

- [x] Search and reranking, measured with 30 questions
- [x] Answers with citations
- [x] Laboratory with eight configurations
- [x] Ingestion, index health and evaluations from the web
- [x] Landing page with recorded results
- [ ] Grade the answers with all the questions
- [ ] Choose the production configuration with those results
- [ ] Publish the landing

## Credits

Built by [Sebastian Villegas](https://github.com/SebastianVillegasVelasquez). The code has the [MIT licence](LICENSE).

The documents are 24 pages of the PostgreSQL 19 manual, which keep [their own licence](corpus/LICENSE). Typefaces: [Besley](https://github.com/indestructible-type/Besley) and [Atkinson Hyperlegible Next](https://github.com/googlefonts/atkinson-hyperlegible-next), under the SIL Open Font License.

<div align="center">
<br>
<sub>It graded itself, and it did not pass. That is the point.</sub>
</div>
