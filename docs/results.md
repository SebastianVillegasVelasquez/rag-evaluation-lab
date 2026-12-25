# Results of the search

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
