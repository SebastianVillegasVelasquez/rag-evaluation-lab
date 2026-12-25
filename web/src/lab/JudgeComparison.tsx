import './JudgeComparison.css'

import type { Evaluation } from '../api/lab'
import { Status } from '../components/Status'
import type { JudgePair } from './evaluations'
import {
  CONTEXT_JUDGES,
  formatScore,
  JUDGE_NAMES,
  METRIC_NAMES,
} from './format'

const CONTEXT_METRICS = ['context_precision', 'context_recall'] as const

/** What changes when the ranges judge the context instead of the model. */
export function JudgeComparison({ pairs }: { pairs: JudgePair[] }) {
  return (
    <>
      <table className="judges">
        <thead className="label">
          <tr>
            <th scope="col">Configuration</th>
            <th scope="col">Judge</th>
            {CONTEXT_METRICS.map((metric) => (
              <th key={metric} scope="col">
                {METRIC_NAMES[metric]}
              </th>
            ))}
            <th scope="col">Verdict</th>
          </tr>
        </thead>
        {pairs.map((pair) => (
          <tbody key={pair.llm.configuration_id}>
            {CONTEXT_JUDGES.map((judge, index) => (
              <tr key={judge}>
                {index === 0 && (
                  <th scope="rowgroup" rowSpan={CONTEXT_JUDGES.length}>
                    <span className="code">{pair.llm.configuration_id}</span>
                    <span className="caption muted">
                      {pair.llm.question_count} questions
                    </span>
                  </th>
                )}
                <td>{JUDGE_NAMES[judge]}</td>
                {CONTEXT_METRICS.map((metric) => (
                  <td key={metric}>{findScore(pair[judge], metric)}</td>
                ))}
                <td>
                  <Status kind={pair[judge].verdict ?? 'none'} />
                </td>
              </tr>
            ))}
          </tbody>
        ))}
      </table>
      <p className="caption muted">
        The same questions and the same fragments. The model reads if a fragment
        is useful for the reference answer. The ranges check if it contains the
        quote of the manual that has the answer, so they give the same result
        every time, but miss other passages that also answer it.
      </p>
    </>
  )
}

function findScore({ metrics }: Evaluation, name: string): string {
  const score = metrics.find(({ metric }) => metric === name)?.score
  return typeof score === 'number' ? formatScore(score) : 'Missing'
}
