import type { Check } from '../api/overview'

type Description = { title: string; meaning: string }

export const CHECKS: Record<Check['name'], Description> = {
  orphan_chunks: {
    title: 'Orphan fragments',
    meaning: 'Their document is gone, but they can still be found.',
  },
  repeated_chunks: {
    title: 'Repeated fragments',
    meaning: 'The same text takes up several places in the results.',
  },
  outdated_documents: {
    title: 'Outdated documents',
    meaning: 'They changed after they were indexed.',
  },
  unindexed_documents: {
    title: 'Documents not indexed',
    meaning: 'They have no fragments, so nobody can find them.',
  },
  other_model_chunks: {
    title: 'Fragments of another model',
    meaning: 'Their vectors cannot be compared with those of the questions.',
  },
}
