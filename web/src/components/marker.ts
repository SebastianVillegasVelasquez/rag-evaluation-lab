const MARKERS = ['yellow', 'green', 'pink']

/** The colour of a fragment, the same in the answer and in the list. */
export function markerColor(fragmentId: string): string {
  const position = Number(fragmentId.slice(1)) - 1
  return `var(--marker-${MARKERS[position % MARKERS.length]})`
}
