import './Score.css'

import type { MetricScore } from '../api/lab'
import { formatScore, isBelowThreshold } from './format'

const WIDTH = 104

/** A score as a number and as a point on a line that marks the threshold. */
export function Score({ metric }: { metric: MetricScore }) {
  const { score, threshold } = metric
  if (score === null) return <span className="muted">Missing</span>

  const isBelow = isBelowThreshold(metric)
  return (
    <span className={isBelow ? 'score score-below' : 'score'}>
      <span>
        {formatScore(score)}
        {isBelow && <span className="visually-hidden"> below threshold</span>}
      </span>
      <svg width={WIDTH} height="18" aria-hidden="true">
        <path className="score-line" d={`M0 9H${WIDTH}`} />
        <path className="score-threshold" d={`M${threshold * WIDTH} 1V17`} />
        <circle cx={score * WIDTH} cy="9" r="4.5" />
      </svg>
    </span>
  )
}
