import { chooseMaximum } from './scale'

it.each([
  [[], 2],
  [[0, null], 2],
  [[1], 1],
  [[3, 1], 4],
  [[41], 100],
  [[0.3], 0.4],
])('ends the scale of %j at %d', (values, maximum) => {
  expect(chooseMaximum(values)).toBeCloseTo(maximum)
})
