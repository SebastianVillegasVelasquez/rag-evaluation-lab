import { parseAnswer } from './citations'
import type { Conversation } from './conversation'
import { FragmentCard } from '../components/FragmentCard'

type FragmentListProps = {
  conversation: Conversation
  selectedId?: string
}

export function FragmentList({ conversation, selectedId }: FragmentListProps) {
  const { status, fragments, answer } = conversation
  const citedIds = parseAnswer(answer).flatMap((part) => part.citations)

  return (
    <section aria-label="Fragments">
      <h2 className="label">
        {status === 'no-answer'
          ? 'Closest fragments, not used'
          : 'Fragments, best match first'}
      </h2>
      {fragments.map((fragment) => (
        <FragmentCard
          key={fragment.id}
          fragment={fragment}
          // Until the answer ends, any of them can still be cited.
          isUnused={status !== 'answering' && !citedIds.includes(fragment.id)}
          isSelected={fragment.id === selectedId}
        />
      ))}
      <p className="fragments-note caption muted">
        Cross-encoder score, from 0 to 1.
      </p>
    </section>
  )
}
