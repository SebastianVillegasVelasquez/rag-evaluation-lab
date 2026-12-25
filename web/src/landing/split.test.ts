import { countCutWords, cut, findStretches } from './split'

const TEXT = 'one two three'

it('repeats the end of each piece at the start of the next one', () => {
  expect(cut(TEXT, 6, 2)).toEqual([
    { start: 0, end: 6 },
    { start: 4, end: 10 },
    { start: 8, end: 13 },
  ])
})

it('does not cut a text that fits', () => {
  expect(cut(TEXT, 50, 10)).toEqual([{ start: 0, end: 13 }])
})

it('says which pieces share each stretch, without losing text', () => {
  const stretches = findStretches(TEXT, cut(TEXT, 8, 2))
  expect(stretches.map(({ pieces }) => pieces)).toEqual([[0], [0, 1], [1]])
  expect(stretches.map(({ text }) => text).join('')).toBe(TEXT)
})

it('counts the pieces that start inside a word', () => {
  // "one |two th|ree": only the second cut breaks a word.
  const pieces = [
    { start: 0, end: 4 },
    { start: 4, end: 10 },
    { start: 10, end: 13 },
  ]
  expect(countCutWords(TEXT, pieces)).toBe(1)
})
