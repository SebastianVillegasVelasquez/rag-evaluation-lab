# RAG System: functional specification

Status: approved on 2026-12-24.
"RAG System" is a working name.

## 1. Purpose

A question answering system over technical documents, with a laboratory that
measures how good its answers are and compares ways of improving them.

It is a public portfolio project. A technical recruiter should understand in
30 seconds what it does, and an engineer should find the decisions behind it in
a few minutes. The message is: **it does not only answer, it shows how well it
answers.**

### Goals

- Answer questions using only the indexed documents, and show the passages used.
- Compare chunking configurations with the same questions and the same metrics.
- Operate the index: ingest, review a document before indexing it, detect drift.
- Keep the history, so an improvement or a regression is visible.
- Run completely on one computer with a single command.

### Non-goals

User accounts, multi-tenancy, conversation memory, OCR, cloud storage, model
fine-tuning, pausing jobs, and changing the production configuration from the
interface.

### Principles

- **No invented figures.** A metric without data says so. Sample data is labelled.
- **Failures are shown.** A configuration that does not pass is a result too.
- **The text of the questions asked by visitors is not stored**, only how each
  query went.

## 2. Documents

The corpus is a selection of the PostgreSQL manual: indexes, `EXPLAIN`,
transactions and concurrency, vacuum, configuration and full text search.
It suits the project because the answers are precise and can be verified.

- The licence covers the documentation and allows copying, modifying and
  distributing it. Its copyright notice and disclaimers must be kept with the
  documents, in `corpus/LICENSE`.
- Version 19 is pinned, because answers change between versions.
- The manual is published as HTML and PDF. A script converts the chosen HTML pages
  to Markdown once, and the result is committed.
- Accepted formats are `.md`, `.docx` and `.pdf` with a text layer.

## 3. How a question is answered

1. **Embed** the question with the same model used for the documents.
2. **Search** the closest chunks by cosine distance.
3. **Rerank** those candidates with a cross-encoder, which reads the question and
   the chunk together, and keep the best ones.
4. **Answer** with a language model that receives only those chunks. The answer
   is streamed.

Initial values: 20 candidates, 3 chunks after reranking. Both are configurable.

When no chunk is relevant enough, the model is told that there is no context and
must say that the documents do not cover the question. This requires a minimum
reranker score. It is chosen by measuring, not guessed.

For each query the system records date, latency, number of chunks and outcome:
answered, failed or cancelled by the visitor.

## 4. Chunking configurations

A configuration is a strategy with a size and an overlap, in characters. Each one
has its own set of chunks, so they can be compared side by side.

| Strategy | What it does | Sizes |
|---|---|---|
| Fixed size | Cuts every N characters | 256, 512, 1024 |
| Sentence | Groups whole sentences up to N | 256, 512, 1024 |
| Recursive | Prefers paragraphs, then sentences, then words | 256, 512 |

The overlap is always about 10 % of the size. Between two runs of one strategy
only the size changes, so a difference can be explained.

One configuration is marked as production and answers the visitors. The starting
one is recursive with 512. It changes in the code, and the change is justified
with an evaluation.

## 5. Measuring quality

### Golden set

About 30 questions written for this project. Each one has:

- the question,
- a reference answer,
- the evidence: an exact quote and the document it comes from.

The evidence is stored as a position in the document, not as a chunk id. This is
what makes the comparison fair: chunks change with every configuration, but the
evidence stays in the same place. A quote that is missing, or that appears more
than once in its document, is an error when the set is built.

The set includes questions that need two passages, and some that the documents do
not answer. The unanswerable ones have no evidence. They are reported apart, as
the share of times the system correctly declines, and do not enter the averages.

### Retrieval metrics

Fast and free, because no language model takes part. A chunk is relevant when it
covers at least half of the evidence.

- **Hit@k:** share of questions with a relevant chunk among the first k.
- **MRR:** how high the first relevant chunk appears, on average.

Both are measured before and after reranking, to show what the reranker adds.

### Answer metrics

A language model acts as judge. All go from 0 to 1.

| Metric | Question it answers | Threshold |
|---|---|---|
| Faithfulness | Is every claim supported by the context? | 0.85 |
| Answer relevancy | Does it answer what was asked? | 0.80 |
| Context precision | Are the useful chunks ranked first? | 0.75 |
| Context recall | Does the context contain what the reference needs? | 0.75 |

**Verdict:** *pass* when all reach their threshold, *review* when the worst is at
most 0.05 below, *fail* otherwise. There is no verdict if a metric is missing.

### Rules of a run

- It keeps the configuration, the version of the golden set, the number of
  questions and the models used to answer and to judge.
- It is compared only with a previous run where all of those match, except the
  configuration when configurations are being compared.
- It states the approximate number of language model calls before starting.
- If the quota runs out, the finished questions are kept and it can be resumed.

**Known limits, to be stated in the interface:** a judge model makes mistakes, and
with 30 questions a small difference between two runs may be noise.

## 6. Ingestion

- Reads the corpus folder and processes one or more configurations.
- Only new or modified documents are embedded again.
- Each document is written completely or not at all, per configuration.
- A document that fails does not stop the rest. Its reason is shown.
- Documents missing from the folder are reported, and removed from the index only
  on request. An empty folder fails the job instead of emptying the index.

**Jobs.** Ingestions, index checks and evaluations are stored in the database and
run one at a time. They can be cancelled, keeping what was done, and retried. If
the process stops, the job is marked as failed at the next start.

**Single document.** Up to 20 MB. The operator sees how it is split, tries a
question against it and only then indexes it. The draft expires after 24 hours.
Replacing an existing document needs confirmation.

**Index health.** A check that only reads, and counts:

- chunks whose document no longer exists,
- chunks with repeated text,
- documents modified after being indexed,
- documents not indexed,
- chunks created with another embedding model.

## 7. Interface

In English. The visual design is defined separately and must not contradict this
section.

| Page | Content | Access |
|---|---|---|
| Landing | What it is, an interactive view of chunking, the path of a question, results, engineering decisions, architecture | Public |
| Ask | Question, streamed answer, chunks used with document and score | Public |
| Lab | Configurations against thresholds, trend, worst answers first | Public to read |
| Ingest | Jobs, progress, errors per document, single document | Operator |
| Overview | Queries, latency, last evaluation, index health | Operator |

- Starting an evaluation or any job needs the operator key. A missing key on the
  server is answered like a wrong one, and logged.
- The landing uses recorded results of real runs, with their date. It works
  without the backend.
- Every page has empty, loading, error and in-progress states. State never depends
  only on colour, and motion respects the reduced motion preference.

## 8. Architecture

One repository:

```text
rag-system/
  api/       Python service: retrieval, ingestion, evaluation, jobs
  web/       React application, landing included
  corpus/    Documents and their licence
  eval/      Golden set
  docs/      Specification, decisions and results
  compose.yaml
```

| Part | Proposal | Reason |
|---|---|---|
| API | Python, FastAPI | The evaluation and model libraries are in Python |
| Database | PostgreSQL with pgvector | Documents, vectors and jobs in one place |
| Embeddings and reranker | Small open models, run locally | Free and repeatable |
| Answer and judge | A hosted model, behind an interface | Can be replaced |
| Web | React, TypeScript, Vite | Static files, easy to publish |

- The API publishes an OpenAPI contract and the web generates its types from it. A
  test fails if they differ.
- Models are kept in a volume, so a new container does not download them again.
- The API reports when it is ready, and the proxy waits for it.
- Continuous integration runs only the part that changed.

**Demo.** The landing is published as a static site. The complete system runs
locally with Docker and is shown in a short video, because the reranker needs
memory and a public chat would spend the quota of the hosted model.

## 9. Origin of the material

This is a personal reimplementation, written from this specification.

- No code, commits, documents, questions, prompts, results or branding of any other
  project are used.
- Figures shown come from running this repository.
- The licence of this repository is still to be chosen.

## 10. Order of work

Each step ends with something that works and can be shown.

1. **Retrieval:** corpus, ingestion of one configuration, search and reranking from
   the command line. Done when Hit@k and MRR are printed for the golden set.
2. **Ask:** API and page with streamed answer and visible chunks.
3. **Lab:** all the configurations, answer metrics, verdict and history.
4. **Operation:** jobs, single document, index health and overview.
5. **Presentation:** landing with real results, README, decisions and video.

The golden set is written in step 1, before tuning anything, so that the results
are not adjusted to the questions.

## 11. Open decisions

- Final name and licence of the repository.
- Hosted model to answer, and a different one to judge if the quota allows it.
