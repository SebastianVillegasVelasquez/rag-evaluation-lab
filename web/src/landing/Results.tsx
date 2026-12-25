import './Results.css'

import { SplitRuler } from '../lab/SplitRuler'
import {
  countQuestions,
  question_count,
  type Result,
  results,
} from './recorded'

const sorted = results.toSorted(
  (one, other) =>
    other.kept_after_rerank - one.kept_after_rerank ||
    other.mrr_after_rerank - one.mrr_after_rerank,
)

/** How often each configuration finds the passage with the answer. */
export function Results() {
  return (
    <table className="results">
      <thead className="label">
        <tr>
          <th scope="col">Configuration</th>
          <th scope="col">Split to scale</th>
          <th scope="col">
            The passage reaches the model
            <span className="caption muted">of {question_count} questions</span>
          </th>
          <th scope="col">
            It is the first one
            <span className="caption muted">before and after reranking</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {sorted.map((result) => (
          <tr key={result.id}>
            <th scope="row">
              <span className="code">{result.id}</span>
              {result.is_production && (
                <span className="caption muted">in production</span>
              )}
            </th>
            <td className="results-split">
              <SplitRuler {...result} />
            </td>
            <td>
              <Bar share={result.kept_after_rerank} />
            </td>
            <td>
              <Change result={result} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Bar({ share }: { share: number }) {
  return (
    <span className="results-bar">
      <span aria-hidden="true">
        <span style={{ width: `${share * 100}%` }} />
      </span>
      {countQuestions(share)}
    </span>
  )
}

const WIDTH = 160

/** From a hollow point, the search alone, to a solid one, after reranking. */
function Change({ result }: { result: Result }) {
  const before = result.first_after_search
  const after = result.first_after_rerank
  return (
    <span className="results-change">
      <svg width={WIDTH + 12} height="18" aria-hidden="true">
        <path className="results-axis" d={`M6 9H${WIDTH + 6}`} />
        <path d={`M${before * WIDTH + 6} 9H${after * WIDTH + 6}`} />
        <circle
          className="results-before"
          cx={before * WIDTH + 6}
          cy="9"
          r="4.5"
        />
        <circle cx={after * WIDTH + 6} cy="9" r="4.5" />
      </svg>
      {countQuestions(before)} to {countQuestions(after)}
    </span>
  )
}
