import './AnswerPanel.css'

import { Button } from '../components/Button'
import { Answer } from './Answer'
import type { Conversation } from './conversation'

type AnswerPanelProps = {
  conversation: Conversation
  onCite: (fragmentId: string) => void
  onRetry: () => void
}

/** What there is to say about the question, in each state of its answer. */
export function AnswerPanel({
  conversation,
  onCite,
  onRetry,
}: AnswerPanelProps) {
  const { status, answer, fragments } = conversation

  switch (status) {
    case 'empty':
      return null

    case 'searching':
      return (
        <>
          <p role="status">Searching the manual</p>
          <div className="placeholder" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        </>
      )

    case 'answering':
    case 'answered':
      return (
        <>
          {status === 'answering' ? (
            <p role="status">Writing the answer</p>
          ) : (
            <Details action="Answered" conversation={conversation} />
          )}
          <Answer
            text={answer}
            fragments={fragments}
            isWriting={status === 'answering'}
            onCite={onCite}
          />
        </>
      )

    case 'no-answer':
      return (
        <>
          <Details action="Checked" conversation={conversation} />
          <p className="no-answer">The manual does not answer this.</p>
          <p className="no-answer-reason">
            No retrieved fragment supports an answer, so the system does not
            write one. The closest fragments are shown for you to check.
          </p>
        </>
      )

    case 'failed':
      return (
        <div className="failure" role="alert">
          <div>
            <h2 className="label">The answer stopped</h2>
            <p>The server did not finish it. Your question is still here.</p>
          </div>
          <Button onClick={onRetry}>Retry question</Button>
        </div>
      )
  }
}

type DetailsProps = { action: string; conversation: Conversation }

function Details({ action, conversation }: DetailsProps) {
  const { latencyMs, configurationId } = conversation
  // They arrive at the end, a moment after the text.
  if (latencyMs === undefined) return null
  return (
    <p className="caption muted" role="status">
      {action} in {(latencyMs / 1000).toFixed(1)} s with{' '}
      <span className="code">{configurationId}</span>.
    </p>
  )
}
