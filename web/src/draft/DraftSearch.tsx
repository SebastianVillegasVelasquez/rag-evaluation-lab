import '../components/field.css'

import { type SubmitEvent, useState } from 'react'

import { type Draft, useDraftSearch } from '../api/drafts'
import { Button } from '../components/Button'
import { ChunkCard } from '../components/ChunkCard'

type DraftSearchProps = { draft: Draft; configurationId: string }

export function DraftSearch({ draft, configurationId }: DraftSearchProps) {
  const [question, setQuestion] = useState('')
  const search = useDraftSearch(draft, configurationId)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    search.mutate(question)
  }

  return (
    <>
      <form onSubmit={submit}>
        <label className="label" htmlFor="draft-question">
          Test a search
        </label>
        <div className="field-row">
          <input
            id="draft-question"
            value={question}
            maxLength={1000}
            onChange={(event) => setQuestion(event.target.value)}
          />
          <Button type="submit" disabled={search.isPending || !question.trim()}>
            {search.isPending ? 'Searching' : 'Search'}
          </Button>
        </div>
      </form>
      <div aria-live="polite">
        {search.isIdle && (
          <p className="draft-note caption muted">
            The three closest fragments will appear here, with their similarity.
          </p>
        )}
        {search.isPending && (
          <p className="draft-note caption muted">
            The first search of a long document can take some minutes.
          </p>
        )}
        {search.isError && (
          <p className="field-error caption">
            The search failed. Try again, or choose the file again.
          </p>
        )}
        {search.data?.map(({ index, text, score }) => (
          <ChunkCard key={index} index={index} note={score.toFixed(2)}>
            {text}
          </ChunkCard>
        ))}
      </div>
    </>
  )
}
