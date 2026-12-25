import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import type { Evaluation } from '../api/lab'
import type { IndexHealth, Usage } from '../api/overview'
import { OverviewPage } from './OverviewPage'

const USAGE: Usage = {
  queries: 1200,
  failed: 2,
  cancelled: 1,
  without_chunks: 3,
  latency: { median: 1900, p95: 4100 },
  daily: [
    { day: '2026-12-24', queries: 0, latency: null },
    { day: '2026-12-25', queries: 12, latency: { median: 1900, p95: 4100 } },
  ],
}

const HEALTH: IndexHealth = {
  health: {
    measured_at: '2026-12-25T10:00:00Z',
    total_chunks: 1500,
    severity: 'critical',
    checks: [
      { name: 'orphan_chunks', count: 0, severity: 'ok' },
      { name: 'repeated_chunks', count: 3, severity: 'ok' },
      { name: 'outdated_documents', count: 1, severity: 'warning' },
      { name: 'other_model_chunks', count: 9, severity: 'critical' },
    ],
  },
  last_check: { status: 'completed', error_code: null },
}

const EVALUATION: Evaluation = {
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
  context_judge: 'llm',
  metrics: [
    { metric: 'faithfulness', score: 0.9, threshold: 0.85, margin: 0.05 },
  ],
  verdict: 'pass',
}

type Data = { evaluations?: Evaluation[]; health?: IndexHealth }

/** Shows the page, and returns the paths that it requests. */
function show({ evaluations = [], health }: Data) {
  const calls: string[] = []
  vi.stubGlobal('fetch', async (url: string, { method }: RequestInit) => {
    const path = url.replace('/api/v1', '')
    calls.push(`${method} ${path}`)
    if (path === '/configurations') {
      return Response.json([{ id: 'recursive-256-20', is_production: true }])
    }
    if (path === '/evaluations') return Response.json(evaluations)
    if (path.startsWith('/usage')) return Response.json(USAGE)
    return health ? Response.json(health) : new Response(null, { status: 500 })
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return calls
}

it('says in the title how production is doing', async () => {
  show({ evaluations: [EVALUATION], health: HEALTH })
  expect(
    await screen.findByText('Production passes, 2 index checks need attention'),
  ).toBeVisible()
  const row = (name: RegExp) => within(screen.getByRole('row', { name }))
  expect(row(/Orphan/).getByText('Clear')).toBeVisible()
  expect(row(/Repeated/).getByText('Acceptable')).toBeVisible()
  expect(row(/Outdated/).getByText('Needs attention')).toBeVisible()
  expect(row(/another model/).getByText('Critical')).toBeVisible()
})

it('shows the queries and the latency of the period', async () => {
  const calls = show({ health: HEALTH })
  expect(await screen.findByText('1,200')).toBeVisible()
  expect(screen.getByText('1.9 s')).toBeVisible()
  const chart = screen.getByRole('img', { name: /^Latency per day/ })
  expect(chart).toHaveAccessibleName(/24 Dec 2026: median unknown/)

  fireEvent.focus(chart)
  expect(
    screen.getByText('25 Dec 2026: median 1.9 s, 95th percentile 4.1 s'),
  ).toBeVisible()

  await userEvent.selectOptions(screen.getByLabelText('Period'), 'Last 30 days')
  expect(calls).toContain('GET /usage?days=30')
})

it('checks the index when it is asked to', async () => {
  const calls = show({ health: { health: null, last_check: null } })
  expect(
    await screen.findByText(
      'Production has no verdict, the index is not checked',
    ),
  ).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Check now' }))
  expect(calls).toContain('POST /index-health/checks')
})

it('waits for the check in progress', async () => {
  show({
    health: { ...HEALTH, last_check: { status: 'running', error_code: null } },
  })
  expect(await screen.findByRole('button', { name: 'Checking' })).toBeDisabled()
})

it('explains why the last check stopped', async () => {
  show({
    health: {
      health: null,
      last_check: { status: 'failed', error_code: 'empty_folder' },
    },
  })
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'the folder has no documents',
  )
})

it('offers to load again after an error', async () => {
  show({})
  expect(await screen.findByText('The overview did not load')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Retry loading' })).toBeVisible()
})
