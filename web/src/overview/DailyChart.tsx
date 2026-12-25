import '../components/chart.css'

import { useActivePoint } from '../components/useActivePoint'
import { chooseMaximum } from './scale'

const WIDTH = 440
const HEIGHT = 220
const LEFT = 44
const RIGHT = 436
const TOP = 12
const BOTTOM = 188

type Series = { name: string; values: (number | null)[] }

type DailyChartProps = {
  name: string
  kind: 'bars' | 'lines'
  /** One for each value, the oldest first. */
  days: string[]
  series: Series[]
  format: (value: number) => string
}

/** One or more measures of every day. The arrow keys go through the days. */
export function DailyChart({
  name,
  kind,
  days,
  series,
  format,
}: DailyChartProps) {
  const step = (RIGHT - LEFT) / days.length
  const firstCentre = LEFT + step / 2
  const { activeIndex, handlers } = useActivePoint({
    width: WIDTH,
    first: firstCentre,
    step,
    count: days.length,
  })

  const maximum = chooseMaximum(series.flatMap(({ values }) => values))
  const x = (index: number) => firstCentre + index * step
  const y = (value: number) => BOTTOM - (value / maximum) * (BOTTOM - TOP)

  function describe(index: number): string {
    const values = series.map((item) => {
      const value = item.values[index]
      return `${item.name} ${value == null ? 'unknown' : format(value)}`
    })
    return `${days[index]}: ${values.join(', ')}`
  }

  return (
    <div className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`${name}. ${days.map((_, index) => describe(index)).join('; ')}`}
        {...handlers}
      >
        {[0, maximum / 2, maximum].map((tick) => (
          <g key={tick}>
            <path className="chart-grid" d={`M${LEFT} ${y(tick)}H${RIGHT}`} />
            <text y={y(tick) + 4}>{format(tick)}</text>
          </g>
        ))}
        {activeIndex !== undefined && (
          <path
            className="chart-cursor"
            d={`M${x(activeIndex)} ${TOP}V${BOTTOM}`}
          />
        )}
        {series.map(({ name, values }, position) => {
          const points = values.flatMap((value, index) =>
            value === null ? [] : [{ x: x(index), y: y(value) }],
          )
          return kind === 'bars' ? (
            <Bars key={name} points={points} step={step} />
          ) : (
            <g key={name} className={position > 0 ? 'chart-secondary' : ''}>
              <polyline
                points={points.map((at) => `${at.x},${at.y}`).join(' ')}
              />
              {/* With many days, the points would hide the line. */}
              {(days.length <= 7 || points.length === 1) &&
                points.map((at) => (
                  <circle key={at.x} cx={at.x} cy={at.y} r="4" />
                ))}
            </g>
          )
        })}
        <text x={LEFT} y={HEIGHT - 4}>
          {days[0]}
        </text>
        {days.length > 1 && (
          <text x={RIGHT} y={HEIGHT - 4} textAnchor="end">
            {days.at(-1)}
          </text>
        )}
      </svg>
      {activeIndex !== undefined && (
        <div className="chart-tooltip caption" aria-hidden="true">
          {describe(activeIndex)}
        </div>
      )}
    </div>
  )
}

type BarsProps = { points: { x: number; y: number }[]; step: number }

function Bars({ points, step }: BarsProps) {
  const width = Math.min(step - 2, 28)
  return points.map((at) => (
    <rect
      key={at.x}
      className="chart-bar"
      x={at.x - width / 2}
      y={at.y}
      width={width}
      height={BOTTOM - at.y}
    />
  ))
}
