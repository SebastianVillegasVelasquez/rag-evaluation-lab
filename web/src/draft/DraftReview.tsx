import './DraftReview.css'

import { useState } from 'react'

import type { Draft } from '../api/drafts'
import { type Configuration, useConfigurations } from '../api/lab'
import { Button } from '../components/Button'
import { DraftSearch } from './DraftSearch'
import { IndexForm } from './IndexForm'
import { PreviewedChunks } from './PreviewedChunks'

type DraftReviewProps = {
  draft: Draft
  onIndexed: () => void
  onDiscard: () => void
}

export function DraftReview({ draft, onIndexed, onDiscard }: DraftReviewProps) {
  const configurations = useConfigurations()
  return (
    <>
      <div className="draft-header">
        <p>
          <span className="code">{draft.filename}</span>{' '}
          <span className="muted">
            {draft.character_count.toLocaleString('en')} characters
          </span>
        </p>
        <Button onClick={onDiscard}>Discard</Button>
      </div>
      {draft.similar_documents.map(({ document_id, similarity }) => (
        <p key={document_id} className="draft-similar">
          {Math.round(similarity * 100)}% of its fragments are already in{' '}
          <span className="code">{document_id}</span>.
        </p>
      ))}
      {configurations.data && (
        <DraftPanels
          draft={draft}
          configurations={configurations.data}
          onIndexed={onIndexed}
        />
      )}
      {configurations.isError && (
        <p role="alert">The configurations did not load. Reload the page.</p>
      )}
    </>
  )
}

type DraftPanelsProps = {
  draft: Draft
  configurations: Configuration[]
  onIndexed: () => void
}

function DraftPanels({ draft, configurations, onIndexed }: DraftPanelsProps) {
  const production = configurations.find((item) => item.is_production)!
  const [configurationId, setConfigurationId] = useState(production.id)
  return (
    <div className="draft-panels">
      <div>
        <div className="draft-cut">
          <h3 className="label">How it is cut</h3>
          <select
            className="code"
            aria-label="Configuration of the preview"
            value={configurationId}
            onChange={(event) => setConfigurationId(event.target.value)}
          >
            {configurations.map(({ id }) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </div>
        <PreviewedChunks draft={draft} configurationId={configurationId} />
      </div>
      <div>
        <DraftSearch
          // The results of another configuration are no longer valid.
          key={configurationId}
          draft={draft}
          configurationId={configurationId}
        />
        <IndexForm
          draft={draft}
          configurations={configurations}
          onIndexed={onIndexed}
        />
      </div>
    </div>
  )
}
