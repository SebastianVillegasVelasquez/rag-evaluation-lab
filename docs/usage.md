# Using it

## Update the index from the API

`rag ingest` does it from the command line. The API does the same in the background:
it keeps a queue of jobs that can be followed, cancelled and retried in the Ingest page.
It asks for the operator key, which is `RAG_OPERATOR_KEY` in `.env`.

- Only new or modified documents are embedded.
- A document that fails does not stop the rest, and the job says why it failed.
- Two processes never change the index at the same time.

## Try a document before indexing it

The Ingest page accepts one `.md`, `.docx` or `.pdf` file of up to 20 MB. It shows how each
configuration cuts it and searches only in it. Nothing is indexed until the operator
confirms it, and what is not confirmed expires after 24 hours. A scanned PDF has no text,
so it is rejected.

## Watch the system

The Overview page also needs the operator key. It shows the queries, their latency, the last
evaluation and the health of the index, which compares it with the documents and counts:

- chunks whose document no longer exists,
- chunks with repeated text,
- documents modified after they were indexed, or not indexed at all,
- chunks created with another embedding model.

## Measure the answers

`rag evaluate` only measures the search. An evaluation also answers the 30 questions, and
the same language model judges the answers with [RAGAS](https://docs.ragas.io). The operator
starts it in the Lab, for one or more configurations, and can cancel it or complete what is
missing. The command line does the same:

```sh
cd api
uv run rag evaluate-answers --limit 3    # a quick try
uv run rag evaluate-answers              # about 300 calls to the model
```

It uses the key of Groq in `.env`, and a model that accepts `reasoning_effort`.

The context can be judged in two ways, chosen in the form of the Lab or with
`--context-judge`:

- `llm`: the language model reads the chunks. About 10 calls for each question.
- `ranges`: each chunk has a start and a length in its document, and is compared with the
  position of the quote that has the answer. About 6 calls, all of them to write the answer
  and to judge it.

The Lab compares both when they had the same questions and the same model.

Every answer is stored when it is scored. If the quota runs out, repeat the command with
`--resume` and the number of the evaluation. The results are at
<http://localhost:5173/lab>.
