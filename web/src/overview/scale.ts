/** A round number for the top of a chart. Its half is also round. */
export function chooseMaximum(values: (number | null)[]): number {
  const highest = Math.max(0, ...values.map((value) => value ?? 0))
  if (highest === 0) return 2
  const power = 10 ** Math.floor(Math.log10(highest))
  return [1, 2, 4, 10].map((n) => n * power).find((n) => n >= highest)!
}
