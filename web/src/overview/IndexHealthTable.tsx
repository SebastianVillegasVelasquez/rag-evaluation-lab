import './IndexHealthTable.css'

import { Link } from 'react-router'

import {
  type Check,
  type IndexHealth,
  isChecking,
  useCheckIndex,
} from '../api/overview'
import { Button } from '../components/Button'
import { Status } from '../components/Status'
import { formatDate } from '../format'
import { CHECKS } from './checks'

/** What the last check of the index found, and the button to repeat it. */
export function IndexHealthTable({ data }: { data: IndexHealth }) {
  const checkIndex = useCheckIndex()
  const { health, last_check } = data
  const isBusy = checkIndex.isPending || isChecking(data)
  return (
    <>
      <div className="health-header">
        <p>
          {health
            ? `${health.total_chunks.toLocaleString('en')} fragments in production, checked on ${formatDate(health.measured_at)}. `
            : 'The index has not been compared with the documents yet. '}
          <Link to="/ingest">Open Ingest</Link>
        </p>
        <Button disabled={isBusy} onClick={() => checkIndex.mutate()}>
          {isBusy ? 'Checking' : 'Check now'}
        </Button>
      </div>
      {!isBusy && (checkIndex.isError || last_check?.status === 'failed') && (
        <p className="health-error" role="alert">
          {last_check?.error_code === 'empty_folder'
            ? 'The last check stopped: the folder has no documents.'
            : 'The last check did not finish. Try again.'}
        </p>
      )}
      {health && (
        <table className="health">
          <thead className="label">
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Found</th>
              <th scope="col">Status</th>
              <th scope="col">What it means</th>
            </tr>
          </thead>
          <tbody>
            {health.checks.map((check) => (
              <tr key={check.name}>
                <th scope="row">{CHECKS[check.name].title}</th>
                <td>{check.count.toLocaleString('en')}</td>
                <td>
                  <CheckStatus check={check} />
                </td>
                <td className="muted">{CHECKS[check.name].meaning}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

function CheckStatus({ check }: { check: Check }) {
  switch (check.severity) {
    case 'ok':
      return <Status kind="pass" name={check.count ? 'Acceptable' : 'Clear'} />
    case 'warning':
      return <Status kind="review" name="Needs attention" />
    case 'critical':
      return <Status kind="fail" name="Critical" />
  }
}
