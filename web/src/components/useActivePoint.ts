import { type KeyboardEvent, type PointerEvent, useState } from 'react'

/** The scale of the horizontal axis, in the units of the drawing. */
type Axis = { width: number; first: number; step: number; count: number }

/** Chooses a point of a chart with the pointer or with the arrow keys. */
export function useActivePoint({ width, first, step, count }: Axis) {
  const [activeIndex, setActiveIndex] = useState<number>()
  const last = count - 1

  function activate(index: number) {
    setActiveIndex(Math.min(Math.max(index, 0), last))
  }

  const handlers = {
    tabIndex: 0,
    onPointerMove(event: PointerEvent<SVGSVGElement>) {
      const box = event.currentTarget.getBoundingClientRect()
      const position = ((event.clientX - box.left) / box.width) * width
      activate(Math.round((position - first) / step))
    },
    onPointerLeave: () => setActiveIndex(undefined),
    onFocus: () => activate(last),
    onBlur: () => setActiveIndex(undefined),
    onKeyDown(event: KeyboardEvent) {
      const current = activeIndex ?? last
      if (event.key === 'ArrowLeft') activate(current - 1)
      if (event.key === 'ArrowRight') activate(current + 1)
    },
  }
  return { activeIndex, handlers }
}
