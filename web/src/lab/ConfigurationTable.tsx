import './ConfigurationTable.css'

import type { Evaluation, MetricScore } from '../api/lab'
import { isActive } from '../api/operation'
import { EvaluationAction } from './EvaluationAction'
import type { Row } from './evaluations'
import { formatScore, METRIC_NAMES } from './format'
import { Score } from './Score'
import { SplitRuler } from './SplitRuler'
import { Status } from '../components/Status'
import { VerdictCause } from './VerdictCause'

type ConfigurationTableProps = {
  rows: Row[]
  metrics: MetricScore[]
  selectedId?: string
  onSelect: (configurationId: string) => void
}

export function ConfigurationTable({
  rows,
  metrics,
  selectedId,
  onSelect,
}: ConfigurationTableProps) {
  // On a phone each row is drawn as a card. The roles keep it a table for a
  // screen reader, which otherwise would lose it with the change of layout.
  return (
    <table className="configurations" role="table">
      <thead role="rowgroup">
        <tr className="label" role="row">
          <th role="columnheader">Configuration</th>
          <th role="columnheader">Split to scale</th>
          {metrics.map(({ metric, threshold }) => (
            <th key={metric} role="columnheader">
              {METRIC_NAMES[metric]}
              <span className="caption muted">
                at least {formatScore(threshold)}
              </span>
            </th>
          ))}
          <th role="columnheader">Verdict and cause</th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {rows.map(({ configuration, latest, finished }) => {
          const { id } = configuration
          return (
            <tr
              key={id}
              role="row"
              className={id === selectedId ? 'configuration-selected' : ''}
            >
              <th role="rowheader">
                {finished ? (
                  <button
                    type="button"
                    className="code"
                    aria-pressed={id === selectedId}
                    onClick={() => onSelect(id)}
                  >
                    {id}
                  </button>
                ) : (
                  <span className="code">{id}</span>
                )}
                {configuration.is_production && (
                  <span className="caption muted">in production</span>
                )}
              </th>
              <td role="cell" className="configuration-split">
                <SplitRuler {...configuration} />
              </td>
              {finished && !(latest && isActive(latest)) ? (
                <Results evaluation={finished} latest={latest} />
              ) : (
                <Progress latest={latest} columns={metrics.length} />
              )}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

type ResultsProps = { evaluation: Evaluation; latest?: Evaluation }

function Results({ evaluation, latest }: ResultsProps) {
  return (
    <>
      {evaluation.metrics.map((metric) => (
        <td key={metric.metric} role="cell">
          <span className="configuration-label caption muted">
            {METRIC_NAMES[metric.metric]}
          </span>
          <Score metric={metric} />
        </td>
      ))}
      <td role="cell" className="configuration-wide">
        <VerdictCause evaluation={evaluation} />
        {latest && <EvaluationAction evaluation={latest} />}
      </td>
    </>
  )
}

type ProgressProps = { latest?: Evaluation; columns: number }

function Progress({ latest, columns }: ProgressProps) {
  const isRunning = latest?.status === 'running'
  return (
    <>
      <td role="cell" colSpan={columns} className="configuration-wide muted">
        {!latest && 'Not evaluated yet'}
        {latest?.status === 'queued' && 'Waiting for its turn'}
        {(latest?.status === 'failed' || latest?.status === 'cancelled') &&
          `Stopped at ${latest.answered_count} of ${latest.question_count} answers`}
        {isRunning && (
          <>
            {latest.answered_count} of {latest.question_count} answers scored
            <progress
              value={latest.answered_count}
              max={latest.question_count}
              aria-label={`Progress of ${latest.configuration_id}`}
            />
          </>
        )}
      </td>
      <td role="cell" className="configuration-wide">
        <Status kind={isRunning ? 'running' : 'none'} />
        {latest && <EvaluationAction evaluation={latest} />}
      </td>
    </>
  )
}
