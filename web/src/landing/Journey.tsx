import './Journey.css'

import { type ReactNode, useState } from 'react'

import { formatDate } from '../format'
import { type JourneyFragment, journey, recorded_on } from './recorded'

const kept = journey.fragments
  .filter(({ rank }) => rank !== null)
  .sort((one, other) => one.rank! - other.rank!)

type Step = { name: string; explanation: string; stage: ReactNode }

const STEPS: Step[] = [
  {
    name: 'Embed',
    explanation:
      'A local model turns the question into a list of numbers. Texts with a similar meaning get similar lists.',
    stage: <Embedding />,
  },
  {
    name: 'Search',
    explanation: `The ${journey.fragments.length} fragments with the closest lists go through. It is fast, and it looks at all of them.`,
    stage: (
      <FragmentList
        fragments={journey.fragments}
        describe={({ similarity }) => `similarity ${similarity.toFixed(3)}`}
      />
    ),
  },
  {
    name: 'Rerank',
    explanation: `A second local model reads the question together with each fragment. The best ${kept.length} stay. It is not always right: here, the fragment with the answer goes from first to second.`,
    stage: (
      <FragmentList
        fragments={kept}
        describe={(fragment) =>
          `score ${fragment.score.toFixed(3)}, it was number ${journey.fragments.indexOf(fragment) + 1}`
        }
      />
    ),
  },
  {
    name: 'Answer',
    explanation: `A language model writes the answer with only those ${kept.length} fragments.`,
    stage: <p className="journey-answer">{journey.answer}</p>,
  },
]

/** The path of a real question, one step at a time. */
export function Journey() {
  const [current, setCurrent] = useState(0)
  return (
    <div className="journey">
      <ol className="journey-steps">
        {STEPS.map(({ name, explanation }, index) => (
          <li key={name} aria-current={index === current ? 'step' : undefined}>
            <button type="button" onClick={() => setCurrent(index)}>
              {index + 1}. {name}
            </button>
            {index === current && <p>{explanation}</p>}
          </li>
        ))}
      </ol>
      <div className="journey-stage" aria-live="polite">
        <p className="caption muted">Question</p>
        <p className="journey-question">{journey.question}</p>
        {STEPS[current]!.stage}
        <p className="caption muted">
          Recorded on {formatDate(recorded_on)} with the configuration in
          production.
        </p>
      </div>
    </div>
  )
}

function Embedding() {
  const highest = Math.max(...journey.embedding.map(Math.abs))
  return (
    <figure className="journey-embedding">
      <div aria-hidden="true">
        {journey.embedding.map((value, index) => (
          <span
            key={index}
            style={{ height: `${(Math.abs(value) / highest) * 50}%` }}
            className={value < 0 ? 'journey-negative' : ''}
          />
        ))}
      </div>
      <figcaption className="caption muted">
        The first {journey.embedding.length} of its {journey.dimensions}{' '}
        numbers. Those below the line are negative.
      </figcaption>
    </figure>
  )
}

type FragmentListProps = {
  fragments: JourneyFragment[]
  describe: (fragment: JourneyFragment) => string
}

function FragmentList({ fragments, describe }: FragmentListProps) {
  return (
    <ol className="journey-fragments">
      {fragments.map((fragment) => (
        <li key={fragment.text}>
          <p className="caption">
            <span className="code">{fragment.document_id}</span>
            <span className="muted">{describe(fragment)}</span>
          </p>
          <p>{fragment.text}</p>
        </li>
      ))}
    </ol>
  )
}
