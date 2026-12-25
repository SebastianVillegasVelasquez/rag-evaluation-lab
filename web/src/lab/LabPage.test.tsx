import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import type { Configuration, EvaluatedAnswer, Evaluation } from '../api/lab'
import { LabPage } from './LabPage'

const CONFIGURATIONS: Configuration[] = [
  { id: 'recursive-256-20', size: 256, overlap: 20, is_production: true },
  { id: 'simple-512-30', size: 512, overlap: 30, is_production: false },
  { id: 'simple-512-50', size: 512, overlap: 50, is_production: false },
]

function buildMetrics(recall: number | null): Evaluation['metrics'] {
  const margin = recall === null ? null : recall - 0.75
  return [
    { metric: 'faithfulness', score: 0.9, threshold: 0.85, margin: 0.05 },
    { metric: 'context_recall', score: recall, threshold: 0.75, margin },
  ]
}

function buildEvaluation(changes: Partial<Evaluation>): Evaluation {
  return {
    id: 1,
    status: 'completed',
    failure_reason: null,
    in_background: true,
    cancel_requested: false,
    created_at: '2026-12-24T10:00:00Z',
    finished_at: '2026-12-24T11:00:00Z',
    configuration_id: 'recursive-256-20',
    golden_set_version: 'v1',
    question_count: 30,
    answered_count: 30,
    llm_model: 'judge-model',
    metrics: buildMetrics(0.8),
    verdict: 'pass',
    ...changes,
  }
}

const ANSWERS: EvaluatedAnswer[] = ['Which index?', 'Which lock?'].map(
  (question) => ({
    question_id: question,
    question,
    reference: `Reference of ${question}`,
    answer: `Answer to ${question}`,
    fragments: [{ id: 'f1', document_id: 'a.md', text: 'Text', score: 0.9 }],
    metrics: buildMetrics(0.2),
  }),
)

/** Answers with the evaluations, or with an error if there are none. */
function show(evaluations?: Evaluation[]) {
  vi.stubGlobal('fetch', async (path: string) => {
    if (path.endsWith('/configurations')) return Response.json(CONFIGURATIONS)
    if (path.endsWith('/answers')) return Response.json(ANSWERS)
    return evaluations
      ? Response.json(evaluations)
      : new Response(null, { status: 500 })
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <LabPage />
    </QueryClientProvider>,
  )
}

async function findRow(name: RegExp) {
  return within(await screen.findByRole('row', { name }))
}

it('compares the last evaluation of every configuration', async () => {
  show([
    buildEvaluation({
      id: 3,
      configuration_id: 'simple-512-30',
      metrics: buildMetrics(0.6),
      verdict: 'fail',
    }),
    buildEvaluation({ id: 2 }),
    buildEvaluation({ id: 1, verdict: 'fail' }),
  ])
  expect(
    await screen.findByText('1 of 3 configurations pass'),
  ).toBeInTheDocument()
  expect((await findRow(/recursive-256-20/)).getByText('Pass')).toBeVisible()
  const failing = await findRow(/simple-512-30/)
  expect(failing.getByText('Fail')).toBeVisible()
  expect(failing.getByText('Context recall −0.15')).toBeVisible()
  const pending = await findRow(/simple-512-50/)
  expect(pending.getByText('Not evaluated yet')).toBeVisible()
})

it('shows the answers of the chosen configuration', async () => {
  show([
    buildEvaluation({ id: 2, configuration_id: 'simple-512-30' }),
    buildEvaluation({ id: 1 }),
  ])
  await userEvent.click(
    await screen.findByRole('button', { name: 'simple-512-30' }),
  )
  expect(
    screen.getByRole('heading', { name: 'Worst answers of simple-512-30' }),
  ).toBeVisible()

  expect(await screen.findByText('Answer to Which index?')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: /Which lock/ }))
  expect(screen.getByText('Answer to Which lock?')).toBeVisible()
})

it('draws only the evaluations that can be compared', async () => {
  show([
    buildEvaluation({ id: 3, created_at: '2026-12-24T10:00:00Z' }),
    buildEvaluation({ id: 2, llm_model: 'other-judge' }),
    buildEvaluation({
      id: 1,
      created_at: '2026-12-20T10:00:00Z',
      metrics: buildMetrics(null),
    }),
  ])
  expect(
    await screen.findByRole('img', { name: /Context recall/ }),
  ).toHaveAccessibleName(
    'Context recall. 20 Dec 2026: missing, 24 Dec 2026: 0.80',
  )
})

it('shows the progress of an evaluation and why another one stopped', async () => {
  show([
    buildEvaluation({
      id: 9,
      configuration_id: 'simple-512-30',
      status: 'running',
      answered_count: 21,
      verdict: null,
    }),
    buildEvaluation({
      id: 8,
      status: 'failed',
      failure_reason: 'llm_quota',
      answered_count: 12,
      verdict: null,
    }),
  ])
  const running = await findRow(/simple-512-30/)
  expect(running.getByText(/21 of 30 answers scored/)).toBeVisible()
  expect(screen.getByRole('alert')).toHaveTextContent(
    'The language model refused more requests.',
  )
})

it('warns when the questions or the judge were not the same', async () => {
  show([
    buildEvaluation({ id: 2, configuration_id: 'simple-512-30' }),
    buildEvaluation({ id: 1, question_count: 5 }),
  ])
  expect(await screen.findByText(/cannot be compared/)).toBeVisible()
})

it('explains how to start when there is nothing yet', async () => {
  show([])
  expect(await screen.findByText('No evaluations yet')).toBeVisible()
})

it('offers to load the scores again after an error', async () => {
  show()
  const retry = await screen.findByRole('button', { name: 'Retry loading' })
  vi.stubGlobal('fetch', async (path: string) =>
    Response.json(path.endsWith('/configurations') ? CONFIGURATIONS : []),
  )
  await userEvent.click(retry)
  expect(await screen.findByText('No evaluations yet')).toBeVisible()
})
