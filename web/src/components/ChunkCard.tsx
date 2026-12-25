import './FragmentCard.css'

import type { ReactNode } from 'react'

import { markerColor } from './marker'

type ChunkCardProps = {
  /** Its position in the document, from 0. */
  index: number
  /** What is said about it, at the end of the header. */
  note: string
  children: ReactNode
}

/** A fragment of a document that is not in the index yet. */
export function ChunkCard({ index, note, children }: ChunkCardProps) {
  const id = `f${index + 1}`
  return (
    <article
      className="fragment"
      style={{ '--marker': markerColor(id) }}
      aria-label={`Fragment ${id}`}
    >
      <header className="fragment-header">
        <span className="tag">{id}</span>
        <span className="fragment-score label">{note}</span>
      </header>
      <p className="fragment-text">{children}</p>
    </article>
  )
}
