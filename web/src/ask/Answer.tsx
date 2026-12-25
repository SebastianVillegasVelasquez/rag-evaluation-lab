import './Answer.css'

import type { Fragment } from '../api/ask'
import { parseAnswer } from './citations'
import { markerColor } from '../components/marker'

type AnswerProps = {
  text: string
  fragments: Fragment[]
  isWriting: boolean
  onCite: (fragmentId: string) => void
}

export function Answer({ text, fragments, isWriting, onCite }: AnswerProps) {
  const knownIds = fragments.map((fragment) => fragment.id)

  return (
    <p className="answer" aria-busy={isWriting}>
      {parseAnswer(text).map((part, index) => {
        // The language model could cite a fragment that does not exist.
        const citations = part.citations.filter((id) => knownIds.includes(id))
        const [firstId] = citations
        if (!firstId) return <span key={index}>{part.text}</span>
        return (
          <mark
            key={index}
            className="answer-cited"
            style={{ '--marker': markerColor(firstId) }}
          >
            {part.text}
            {citations.map((id) => (
              <button
                key={id}
                type="button"
                className="answer-citation tag"
                aria-label={`Show fragment ${id}`}
                onClick={() => onCite(id)}
              >
                {id}
              </button>
            ))}
          </mark>
        )
      })}
      {isWriting && <span className="answer-caret" aria-hidden="true" />}
    </p>
  )
}
