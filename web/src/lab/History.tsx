import './History.css'

import type { Evaluation } from '../api/lab'
import { formatDate } from '../format'
import { formatScore, METRIC_NAMES } from './format'
import { TrendChart } from './TrendChart'

/** How each metric of a configuration changed, from the oldest evaluation. */
export function History({ evaluations }: { evaluations: Evaluation[] }) {
  const latest = evaluations.at(-1)
  if (!latest || evaluations.length < 2) {
    return (
      <p className="muted">
        It needs at least two evaluations with the same questions and the same
        judge.
      </p>
    )
  }
  return (
    <>
      <div className="history">
        {latest.metrics.map(({ metric, score, threshold }, position) => (
          <figure key={metric}>
            <figcaption>
              <span className="label">{METRIC_NAMES[metric]}</span>
              <span>{formatScore(score)}</span>
            </figcaption>
            <TrendChart
              name={METRIC_NAMES[metric]}
              threshold={threshold}
              points={evaluations.map((evaluation) => ({
                label: formatDate(evaluation.created_at),
                value: evaluation.metrics[position]?.score ?? null,
              }))}
            />
          </figure>
        ))}
      </div>
      <p className="caption muted">The dashed line is the threshold.</p>
    </>
  )
}
