import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import type { Job, JobDocument } from '../api/operation'
import { OperatorGate } from '../operator/OperatorGate'
import { OperatorKeyProvider } from '../operator/OperatorKeyProvider'
import { IngestPage } from './IngestPage'

const KEY = 'right key'

const CONFIGURATIONS = [
  { id: 'recursive-256-20', size: 256, overlap: 20, is_production: true },
  { id: 'simple-512-30', size: 512, overlap: 30, is_production: false },
]

const NO_DOCUMENTS = {
  total: 0,
  pending: 0,
  failed: 0,
  skipped: 0,
  new: 0,
  modified: 0,
  unchanged: 0,
  deleted: 0,
}

function buildJob(
  changes: Partial<Omit<Job, 'counts'>> & { counts?: Partial<Job['counts']> },
): Job {
  return {
    id: 1,
    kind: 'ingestion',
    status: 'completed',
    configuration_ids: ['recursive-256-20'],
    delete_missing: false,
    cancel_requested: false,
    created_at: '2026-12-24T10:00:00Z',
    started_at: null,
    finished_at: null,
    error_code: null,
    error_message: null,
    ...changes,
    counts: { ...NO_DOCUMENTS, ...changes.counts },
  }
}

function buildDocument(changes: Partial<JobDocument>): JobDocument {
  return {
    document_id: 'a.md',
    configuration_id: 'recursive-256-20',
    status: 'indexed',
    change: 'new',
    chunk_count: 3,
    error_code: null,
    error_message: null,
    ...changes,
  }
}

type Call = { path: string; body: unknown }

/** Enters the page with the key, and returns the changes that it requests. */
async function enter(
  jobs: Job[],
  documents: JobDocument[] = [],
  postStatus = 202,
) {
  const posts: Call[] = []
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/configurations') return Response.json(CONFIGURATIONS)
    const authorization = new Headers(options.headers).get('Authorization')
    if (authorization !== `Bearer ${KEY}`) {
      return new Response(null, { status: 401 })
    }
    if (options.method === 'POST') {
      const body = options.body ? JSON.parse(options.body as string) : undefined
      posts.push({ path, body })
      return Response.json({}, { status: postStatus })
    }
    if (path === '/operator') return new Response(null, { status: 204 })
    if (path === '/folder') {
      return Response.json({ supported_count: 24, unsupported: ['b.xlsx'] })
    }
    return Response.json(path === '/jobs' ? jobs : documents)
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <OperatorKeyProvider>
        <OperatorGate>
          <IngestPage />
        </OperatorGate>
      </OperatorKeyProvider>
    </QueryClientProvider>,
  )
  await writeKey(KEY)
  return posts
}

async function writeKey(key: string) {
  await userEvent.type(screen.getByLabelText('Operator key'), key)
  await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
}

async function findRow(name: RegExp) {
  return within(await screen.findByRole('row', { name }))
}

it('asks for the key again when it is wrong', async () => {
  vi.stubGlobal('fetch', async () => new Response(null, { status: 401 }))
  render(
    <OperatorKeyProvider>
      <OperatorGate>The page</OperatorGate>
    </OperatorKeyProvider>,
  )
  await writeKey('wrong')
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'That key was not accepted.',
  )
  expect(screen.getByLabelText('Operator key')).toHaveValue('')
  expect(screen.queryByText('The page')).not.toBeInTheDocument()
})

it('starts an ingestion with the chosen configurations', async () => {
  const posts = await enter([])
  expect(await screen.findByText('No ingestions yet')).toBeVisible()
  expect(await screen.findByText('Not supported: b.xlsx.')).toBeVisible()
  await userEvent.click(screen.getByLabelText('simple-512-30'))
  await userEvent.click(screen.getByLabelText(/that left the folder/))
  await userEvent.click(screen.getByRole('button', { name: 'Start ingestion' }))
  expect(posts).toEqual([
    {
      path: '/ingestions',
      body: {
        configuration_ids: ['recursive-256-20', 'simple-512-30'],
        delete_missing: true,
      },
    },
  ])
})

it('says that another ingestion is active', async () => {
  await enter([], [], 409)
  await userEvent.click(
    await screen.findByRole('button', { name: 'Start ingestion' }),
  )
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Another ingestion has not finished yet.',
  )
})

it('shows the progress of a job and cancels it', async () => {
  const posts = await enter(
    [
      buildJob({
        id: 7,
        status: 'running',
        counts: { total: 24, pending: 20 },
      }),
    ],
    [buildDocument({ status: 'pending', change: null, chunk_count: null })],
  )
  expect(await screen.findByText('4 of 24 finished')).toBeVisible()
  expect((await findRow(/a\.md/)).getByText('Waiting')).toBeVisible()
  expect(
    await screen.findByRole('button', { name: 'A job is running' }),
  ).toBeDisabled()
  await userEvent.click(screen.getByRole('button', { name: 'Cancel job' }))
  expect(posts).toEqual([{ path: '/jobs/7/cancel', body: undefined }])
})

it('says why a document failed and retries the job', async () => {
  const posts = await enter(
    [
      buildJob({
        id: 7,
        status: 'completed_with_errors',
        counts: { total: 24, new: 1, unchanged: 22, failed: 1 },
      }),
    ],
    [
      buildDocument({}),
      buildDocument({
        document_id: 'b.md',
        status: 'failed',
        error_code: 'without_text',
      }),
    ],
  )
  expect(await screen.findByText('1 of 2 changes done, 1 failed')).toBeVisible()
  expect(
    (await findRow(/b\.md/)).getByText('The file has no text.'),
  ).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
  expect(posts).toEqual([{ path: '/jobs/7/retry', body: undefined }])
})

it('explains why a job stopped and lists the earlier ones', async () => {
  await enter([
    buildJob({ id: 2, status: 'failed', error_code: 'empty_folder' }),
    buildJob({ id: 1, counts: { total: 24, new: 2, unchanged: 22 } }),
  ])
  expect(await screen.findByText('Job 2 stopped')).toBeVisible()
  expect(screen.getByRole('alert')).toHaveTextContent(
    'The folder has no documents. The index did not change.',
  )
  expect(screen.getByText('2 new, 22 unchanged')).toBeVisible()
})
