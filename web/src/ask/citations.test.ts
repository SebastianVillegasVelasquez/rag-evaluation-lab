import { parseAnswer } from './citations'

const plain = (text: string) => ({ text, citations: [] })

it('marks only the sentence that cites', () => {
  expect(parseAnswer('Yes. It takes a lock [f2]. Be careful.')).toEqual([
    plain('Yes. '),
    { text: 'It takes a lock', citations: ['f2'] },
    plain('. Be careful.'),
  ])
})

it('accepts the citation after the period', () => {
  expect(parseAnswer('No. It is safe. [f1]')).toEqual([
    plain('No. '),
    { text: 'It is safe.', citations: ['f1'] },
  ])
})

it('accepts several citations together', () => {
  expect(parseAnswer('It is safe [f1][f3]')).toEqual([
    { text: 'It is safe', citations: ['f1', 'f3'] },
  ])
})

it.each(['It is safe [', 'It is safe [f', 'It is safe [f1'])(
  'hides a citation that is still being written: %s',
  (answer) => {
    expect(parseAnswer(answer)).toEqual([plain('It is safe')])
  },
)

it('has no parts before the first word', () => {
  expect(parseAnswer('')).toEqual([])
})
