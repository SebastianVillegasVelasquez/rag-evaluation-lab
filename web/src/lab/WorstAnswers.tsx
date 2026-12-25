import './WorstAnswers.css'

import { useState } from 'react'

import {
  type EvaluatedAnswer,
  type Evaluation,
  type MetricScore,
  useAnswers,
} from '../api/lab'
import { Button } from '../components/Button'
import { ErrorNotice } from '../components/ErrorNotice'
import { FragmentCard } from '../components/FragmentCard'
import { formatScore, isBelowThreshold, METRIC_NAMES } from './format'

const SHOWN = 5

export function WorstAnswers({ evaluation }: { evaluation: Evaluation }) {
  const { data: answers, isError, refetch } = useAnswers(evaluation)
  const [selected, setSelected] = useState(0)

  if (isError) {
    return (
      <ErrorNotice
        title="The answers did not load"
        action={<Button onClick={() => refetch()}>Retry loading</Button>}
      >
        The scores above are not affected.
      </ErrorNotice>
    )
  }
  if (!answers) return <p role="status">Loading the answers</p>

  const worst = answers.slice(0, SHOWN)
  const answer = worst[selected]
  return (
    <>
      <p className="muted">
        The {worst.length} lowest of {answers.length}, sorted by the metric
        furthest below its threshold.
      </p>
      <div className="worst">
        <ol>
          {worst.map((item, index) => (
            <li key={item.question_id}>
              <button
                type="button"
                aria-pressed={index === selected}
                onClick={() => setSelected(index)}
              >
                <Weakest metric={findWeakest(item)} />
                <span className="worst-question">{item.question}</span>
              </button>
            </li>
          ))}
        </ol>
        {answer && <AnswerDetail answer={answer} />}
      </div>
    </>
  )
}

/** Undefined if no metric was measured. */
function findWeakest({ metrics }: EvaluatedAnswer): MetricScore | undefined {
  return metrics
    .filter(({ margin }) => margin !== null)
    .sort((one, other) => one.margin! - other.margin!)[0]
}

function Weakest({ metric }: { metric?: MetricScore }) {
  if (!metric) return <span className="caption muted">Not scored</span>
  return (
    <span>
      <span className="worst-score">{formatScore(metric.score)}</span>{' '}
      <span className="caption muted">{METRIC_NAMES[metric.metric]}</span>
    </span>
  )
}

function AnswerDetail({ answer }: { answer: EvaluatedAnswer }) {
  return (
    <article>
      <h3>{answer.question}</h3>
      <ul className="answer-scores caption">
        {answer.metrics.map((metric) => (
          <li key={metric.metric}>
            {METRIC_NAMES[metric.metric]}{' '}
            <strong>{formatScore(metric.score)}</strong>
            {isBelowThreshold(metric) && ' below'}
          </li>
        ))}
      </ul>
      <div className="answer-pair">
        <div>
          <h4 className="label">Answer</h4>
          <p>{answer.answer}</p>
        </div>
        <div>
          <h4 className="label">Reference answer</h4>
          <p>{answer.reference}</p>
        </div>
      </div>
      <h4 className="label">Retrieved context</h4>
      {answer.fragments.length === 0 && <p className="muted">None.</p>}
      {answer.fragments.map((fragment) => (
        <FragmentCard key={fragment.id} fragment={fragment} />
      ))}
    </article>
  )
}
