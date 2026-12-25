import './VerdictRules.css'

import type { ContextJudge } from '../api/lab'
import { Status } from '../components/Status'

type VerdictRulesProps = { contextJudge: ContextJudge }

export function VerdictRules({ contextJudge }: VerdictRulesProps) {
  return (
    <div className="caption">
      <ul className="rules">
        <li>
          <Status kind="pass" /> all four thresholds met
        </li>
        <li>
          <Status kind="review" /> the worst metric misses by 0.05 or less
        </li>
        <li>
          <Status kind="fail" /> a metric misses by more than 0.05
        </li>
        <li>
          <Status kind="none" /> a metric is missing
        </li>
      </ul>
      <p className="muted">
        The scores are averages. The judge is a language model, so it makes
        mistakes, and with few questions a small gap may be noise.
        {contextJudge === 'ranges' &&
          ' The precision and the recall of the context come from the position of the fragments, without a model.'}
      </p>
    </div>
  )
}
