import './FragmentCard.css'

import type { Fragment } from '../api/ask'
import { markerColor } from './marker'

type FragmentCardProps = {
  fragment: Fragment
  isUnused?: boolean
  isSelected?: boolean
}

export function FragmentCard({
  fragment,
  isUnused = false,
  isSelected = false,
}: FragmentCardProps) {
  const page = fragment.document_id.replace(/\.md$/, '')
  const classNames = ['fragment']
  if (isUnused) classNames.push('fragment-unused')
  if (isSelected) classNames.push('fragment-selected')

  return (
    <article
      id={fragment.id}
      className={classNames.join(' ')}
      style={{ '--marker': markerColor(fragment.id) }}
      aria-label={`Fragment ${fragment.id}`}
    >
      <header className="fragment-header">
        <span className="tag">{fragment.id}</span>
        <a
          className="caption"
          href={`https://www.postgresql.org/docs/19/${page}.html`}
        >
          {page}
        </a>
        <span className="fragment-score label">
          {fragment.score.toFixed(2)}
        </span>
      </header>
      <p className="fragment-text">{fragment.text}</p>
    </article>
  )
}
