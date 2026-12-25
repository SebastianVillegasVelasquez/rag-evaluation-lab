import './UsageCharts.css'

import { type Usage, useUsage } from '../api/overview'
import { formatDate } from '../format'
import { DailyChart } from './DailyChart'

const PERIODS = [
  { days: 1, name: 'Today' },
  { days: 7, name: 'Last 7 days' },
  { days: 30, name: 'Last 30 days' },
  { days: 90, name: 'Last 90 days' },
]

type UsageChartsProps = { days: number; onChange: (days: number) => void }

export function UsageCharts({ days, onChange }: UsageChartsProps) {
  const usage = useUsage(days)
  return (
    <>
      <label className="period label">
        Period
        <select
          value={days}
          onChange={(event) => onChange(Number(event.target.value))}
        >
          {PERIODS.map(({ days, name }) => (
            <option key={days} value={days}>
              {name}
            </option>
          ))}
        </select>
      </label>
      {usage.isError && <p role="alert">The queries did not load.</p>}
      {usage.data && <Charts usage={usage.data} />}
    </>
  )
}

function Charts({ usage }: { usage: Usage }) {
  const { queries, failed, cancelled, without_chunks, latency, daily } = usage
  const days = daily.map(({ day }) => formatDay(day))
  return (
    <div className="usage">
      <section aria-label="Queries">
        <h2 className="label">Queries</h2>
        <p className="usage-figure">{queries.toLocaleString('en')}</p>
        <p className="muted">
          {failed} failed, {cancelled} cancelled by the visitor and{' '}
          {without_chunks} without any fragment
        </p>
        <DailyChart
          name="Queries per day"
          kind="bars"
          days={days}
          series={[{ name: 'queries', values: daily.map((d) => d.queries) }]}
          format={String}
        />
      </section>
      <section aria-label="Latency">
        <h2 className="label">Latency</h2>
        <p className="usage-figure">
          {latency ? formatSeconds(latency.median) : 'No answers'}
        </p>
        <p className="muted">
          {latency
            ? `median time to a full answer; 95 of 100 take less than ${formatSeconds(latency.p95)}`
            : 'Nothing was answered in this period'}
        </p>
        <DailyChart
          name="Latency per day"
          kind="lines"
          days={days}
          series={[
            {
              name: 'median',
              values: daily.map((d) => toSeconds(d, 'median')),
            },
            {
              name: '95th percentile',
              values: daily.map((d) => toSeconds(d, 'p95')),
            },
          ]}
          format={(seconds) => `${seconds.toFixed(1)} s`}
        />
        <p className="caption muted">
          Solid line: median. Dashed line: 95th percentile.
        </p>
      </section>
    </div>
  )
}

/** Without a time, the browser would read it in UTC and could show another day. */
function formatDay(day: string): string {
  return formatDate(`${day}T00:00`)
}

function formatSeconds(milliseconds: number): string {
  return `${(milliseconds / 1000).toFixed(1)} s`
}

function toSeconds(
  { latency }: Usage['daily'][number],
  measure: 'median' | 'p95',
): number | null {
  return latency && latency[measure] / 1000
}
