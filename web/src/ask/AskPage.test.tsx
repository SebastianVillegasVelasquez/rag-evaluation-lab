import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import type { AnswerEvent } from '../api/ask'
import { AskPage } from './AskPage'

const FRAGMENTS: AnswerEvent = {
  type: 'fragments',
  fragments: [
    { id: 'f1', document_id: 'wal.md', text: 'No corruption.', score: 0.96 },
    { id: 'f2', document_id: 'mvcc.md', text: 'Unrelated.', score: 0.12 },
  ],
}
const DONE: AnswerEvent = {
  type: 'done',
  configuration_id: 'recursive-256-20',
  latency_ms: 1900,
}

function answerWith(...events: AnswerEvent[]) {
  const body = events.map((event) => JSON.stringify(event)).join('\n')
  const fetch = vi.fn(async () => new Response(body))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

async function ask(question: string) {
  render(<AskPage />)
  await userEvent.type(screen.getByLabelText('Question'), `${question}{Enter}`)
}

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn()
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

it('shows the answer and leads to the fragment that it cites', async () => {
  const text = 'No, it is safe [f1].'
  const fetch = answerWith(FRAGMENTS, { type: 'text', text }, DONE)
  await ask('Is it safe?')

  expect(await screen.findByText(/Answered in 1.9 s/)).toBeVisible()
  expect(fetch).toHaveBeenCalledWith(
    '/api/v1/ask',
    expect.objectContaining({ body: '{"question":"Is it safe?"}' }),
  )
  const cited = screen.getByRole('article', { name: 'Fragment f1' })
  const unused = screen.getByRole('article', { name: 'Fragment f2' })
  expect(cited).not.toHaveClass('fragment-unused')
  expect(unused).toHaveClass('fragment-unused')

  await userEvent.click(
    screen.getByRole('button', { name: 'Show fragment f1' }),
  )
  expect(cited).toHaveClass('fragment-selected')
})

it('says when the manual does not have the answer', async () => {
  answerWith(FRAGMENTS, { type: 'no_answer' }, DONE)
  await ask('MySQL?')
  expect(
    await screen.findByText('The manual does not answer this.'),
  ).toBeVisible()
  expect(screen.getByText('Closest fragments, not used')).toBeVisible()
})

it('offers to retry an answer that was cut', async () => {
  answerWith(FRAGMENTS, { type: 'text', text: 'No, it' })
  await ask('Is it safe?')
  const retry = await screen.findByRole('button', { name: 'Retry question' })

  answerWith(FRAGMENTS, { type: 'text', text: 'No.' }, DONE)
  await userEvent.click(retry)
  expect(await screen.findByText('No.')).toBeVisible()
})

it('asks for a question before sending it', async () => {
  const fetch = answerWith()
  await ask('  ')
  expect(screen.getByRole('alert')).toHaveTextContent('Write a question first.')
  expect(fetch).not.toHaveBeenCalled()
})

it('says that the answer stopped when the server fails', async () => {
  answerWith(FRAGMENTS, { type: 'text', text: 'No, it' }, { type: 'error' })
  await ask('Is it safe?')
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'The answer stopped',
  )
})
