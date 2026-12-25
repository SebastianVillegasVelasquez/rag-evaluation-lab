import type { Evaluation } from '../api/lab'
import { formatMargin, isBelowThreshold, METRIC_NAMES } from './format'
import { Status } from '../components/Status'

/** The verdict of an evaluation and the metrics that explain it. */
export function VerdictCause({ evaluation }: { evaluation: Evaluation }) {
  return (
    <>
      <Status kind={evaluation.verdict ?? 'none'} />
      <p className="caption">{explain(evaluation)}</p>
    </>
  )
}

function explain({ metrics }: Evaluation): string {
  const missing = metrics.filter(({ score }) => score === null)
  if (missing.length > 0) {
    return `${missing.map(({ metric }) => METRIC_NAMES[metric]).join(', ')} missing`
  }
  const below = metrics.filter(isBelowThreshold)
  if (below.length === 0) return 'All four thresholds met'
  return below
    .map(
      ({ metric, margin }) =>
        `${METRIC_NAMES[metric]} ${formatMargin(margin!)}`,
    )
    .join(', ')
}
