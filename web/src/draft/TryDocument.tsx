import { useState } from 'react'

import { type Draft, useDiscardDraft } from '../api/drafts'
import { DraftReview } from './DraftReview'
import { FilePicker } from './FilePicker'

/** Shows how a document would be cut and found, before it is in the index. */
export function TryDocument() {
  const [draft, setDraft] = useState<Draft>()
  const discard = useDiscardDraft()

  if (!draft) return <FilePicker onRead={setDraft} />
  return (
    <DraftReview
      draft={draft}
      onIndexed={() => setDraft(undefined)}
      onDiscard={() => {
        discard.mutate(draft)
        setDraft(undefined)
      }}
    />
  )
}
