import './TrendChart.css'

import { type KeyboardEvent, type PointerEvent, useState } from 'react'

const WIDTH = 300
const HEIGHT = 170
const LEFT = 30
const RIGHT = 292
const TOP = 10
const BOTTOM = 142
const TICKS = [0, 0.5, 1]

type Point = { label: string; value: number | null }

type TrendChartProps = {
  name: string
  /** At least two, the oldest first. */
  points: Point[]
  threshold: number
}

/** The scores of a metric over time. The arrow keys go through the points. */
export function TrendChart({ name, points, threshold }: TrendChartProps) {
  const [activeIndex, setActiveIndex] = useState<number>()
  const last = points.length - 1
  const step = (RIGHT - LEFT) / last

  const x = (index: number) => LEFT + index * step
  const y = (value: number) => BOTTOM - value * (BOTTOM - TOP)

  const measured = points.flatMap(({ value }, index) =>
    value === null ? [] : [{ x: x(index), y: y(value) }],
  )
  const active = activeIndex === undefined ? undefined : points[activeIndex]

  function activate(index: number) {
    setActiveIndex(Math.min(Math.max(index, 0), last))
  }

  function followPointer(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    const position = ((event.clientX - box.left) / box.width) * WIDTH
    activate(Math.round((position - LEFT) / step))
  }

  function followArrows(event: KeyboardEvent) {
    const current = activeIndex ?? last
    if (event.key === 'ArrowLeft') activate(current - 1)
    if (event.key === 'ArrowRight') activate(current + 1)
  }

  return (
    <div className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`${name}. ${points.map(describe).join(', ')}`}
        tabIndex={0}
        onPointerMove={followPointer}
        onPointerLeave={() => setActiveIndex(undefined)}
        onFocus={() => activate(last)}
        onBlur={() => setActiveIndex(undefined)}
        onKeyDown={followArrows}
      >
        {TICKS.map((tick) => (
          <g key={tick}>
            <path className="chart-grid" d={`M${LEFT} ${y(tick)}H${RIGHT}`} />
            <text y={y(tick) + 4}>{tick.toFixed(1)}</text>
          </g>
        ))}
        <path
          className="chart-threshold"
          d={`M${LEFT} ${y(threshold)}H${RIGHT}`}
        />
        <polyline points={measured.map((at) => `${at.x},${at.y}`).join(' ')} />
        {measured.map((at) => (
          <circle key={at.x} cx={at.x} cy={at.y} r="4" />
        ))}
        {activeIndex !== undefined && (
          <path
            className="chart-cursor"
            d={`M${x(activeIndex)} ${TOP}V${BOTTOM}`}
          />
        )}
        <text x={LEFT} y={HEIGHT - 4}>
          {points[0]?.label}
        </text>
        <text x={RIGHT} y={HEIGHT - 4} textAnchor="end">
          {points[last]?.label}
        </text>
      </svg>
      {active && (
        <div className="chart-tooltip caption" aria-hidden="true">
          {describe(active)}
        </div>
      )}
    </div>
  )
}

function describe({ label, value }: Point): string {
  return `${label}: ${value === null ? 'missing' : value.toFixed(2)}`
}
