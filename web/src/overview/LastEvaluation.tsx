import './LastEvaluation.css'

import { Link } from 'react-router'

import type { Evaluation } from '../api/lab'
import { formatDate } from '../format'
import { formatScore, METRIC_NAMES } from '../lab/format'
import { Score } from '../lab/Score'
import { VerdictCause } from '../lab/VerdictCause'

/** The last evaluation with results of the configuration in production. */
export function LastEvaluation({ evaluation }: { evaluation?: Evaluation }) {
  if (!evaluation) {
    return (
      <p>
        The configuration in production has no results yet.{' '}
        <Link to="/lab">Open the Lab</Link>
      </p>
    )
  }
  return (
    <>
      <div className="last-evaluation">
        <div>
          <VerdictCause evaluation={evaluation} />
        </div>
        {evaluation.metrics.map((metric) => (
          <div key={metric.metric}>
            <p className="label">{METRIC_NAMES[metric.metric]}</p>
            <Score metric={metric} />
            <p className="caption muted">
              at least {formatScore(metric.threshold)}
            </p>
          </div>
        ))}
      </div>
      <p className="caption muted">
        <span className="code">{evaluation.configuration_id}</span>,{' '}
        {evaluation.question_count} questions,{' '}
        {formatDate(evaluation.started_at)}. <Link to="/lab">Open the Lab</Link>
      </p>
    </>
  )
}
