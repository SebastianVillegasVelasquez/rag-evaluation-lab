import type { Configuration } from '../api/lab'

const WIDTH = 112
/** Characters that fit in the drawing. */
const TEXT_LENGTH = 1600
const SCALE = WIDTH / TEXT_LENGTH

/** Draws, to scale, how a configuration cuts the start of a text. */
export function SplitRuler({ size, overlap }: Configuration) {
  const starts = []
  for (let start = 0; start < TEXT_LENGTH - overlap; start += size - overlap) {
    starts.push(start)
  }
  return (
    <svg width={WIDTH} height="14" fill="var(--ink)" aria-hidden="true">
      {starts.map((start, index) => (
        <rect
          key={start}
          x={start * SCALE}
          // In two lines, so that the overlap can be seen.
          y={index % 2 === 0 ? 1 : 8}
          width={Math.min(size, TEXT_LENGTH - start) * SCALE - 1}
          height="5"
        />
      ))}
    </svg>
  )
}
