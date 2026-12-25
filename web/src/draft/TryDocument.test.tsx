import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import type { Draft, Preview } from '../api/drafts'
import { TryDocument } from './TryDocument'

const CONFIGURATIONS = [
  { id: 'recursive-256-20', size: 256, overlap: 20, is_production: true },
  { id: 'simple-512-30', size: 512, overlap: 30, is_production: false },
]

const DRAFT: Draft = {
  id: 'draft-1',
  filename: 'cats.md',
  document_id: 'uploads/cats.md',
  character_count: 1200,
  replaces_existing: false,
  similar_documents: [],
  expires_at: '2026-12-26T10:00:00Z',
}

const PREVIEW: Preview = {
  chunk_count: 51,
  average_tokens: 40,
  min_tokens: 10,
  max_tokens: 600,
  truncated_count: 1,
  chunks: [
    {
      index: 0,
      text: 'Cats sleep a lot',
      token_count: 10,
      overlap: 0,
      is_truncated: false,
    },
    {
      index: 1,
      text: 'a lot and hunt',
      token_count: 600,
      overlap: 5,
      is_truncated: true,
    },
  ],
}

type Call = { method: string; path: string; body?: unknown }
type Answers = { upload?: Response; index?: Response }

/** Chooses a file, and returns the calls that the page makes. */
async function chooseFile({ upload, index }: Answers = {}) {
  const calls: Call[] = []
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    const path = url.replace('/api/v1', '')
    const { method = 'GET', body } = options
    calls.push({
      method,
      path,
      body: typeof body === 'string' ? JSON.parse(body) : body,
    })
    if (path === '/configurations') return Response.json(CONFIGURATIONS)
    if (path === '/uploads') return upload ?? Response.json(DRAFT)
    if (path.includes('/chunks')) return Response.json(PREVIEW)
    if (path.endsWith('/search')) {
      return Response.json([{ index: 1, text: 'and hunt', score: 0.871 }])
    }
    if (path.endsWith('/index')) return index ?? Response.json({})
    return new Response(null, { status: 204 })
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <TryDocument />
    </QueryClientProvider>,
  )
  await userEvent.upload(
    screen.getByLabelText('Choose a file'),
    new File(['Cats'], 'cats.md'),
  )
  return calls
}

it('shows how the document is cut', async () => {
  const calls = await chooseFile()
  expect(calls[0]!.body).toBeInstanceOf(FormData)
  const second = within(await screen.findByLabelText('Fragment f2'))
  expect(second.getByText('600 tokens, too long')).toBeVisible()
  expect(second.getByText('a lot').tagName).toBe('MARK')
  expect(screen.getByText(/1 are too long/)).toBeVisible()

  await userEvent.click(
    screen.getByRole('button', { name: 'Show more fragments' }),
  )
  expect(calls.at(-1)!.path).toBe(
    '/uploads/draft-1/chunks?configuration_id=recursive-256-20&offset=50&limit=50',
  )
  await userEvent.selectOptions(
    screen.getByLabelText('Configuration of the preview'),
    'simple-512-30',
  )
  expect(calls.at(-1)!.path).toContain('configuration_id=simple-512-30')
})

it('searches only in the document', async () => {
  const calls = await chooseFile()
  await userEvent.type(await screen.findByLabelText('Test a search'), 'Hunt?')
  await userEvent.click(screen.getByRole('button', { name: 'Search' }))
  expect(await screen.findByText('0.87')).toBeVisible()
  expect(calls.at(-1)).toEqual({
    method: 'POST',
    path: '/uploads/draft-1/search',
    body: { configuration_id: 'recursive-256-20', question: 'Hunt?' },
  })
})

it('indexes the document in the chosen configurations', async () => {
  const calls = await chooseFile()
  await userEvent.click(await screen.findByLabelText('simple-512-30'))
  await userEvent.click(screen.getByRole('button', { name: 'Index document' }))
  expect(await screen.findByLabelText('Choose a file')).toBeInTheDocument()
  expect(calls.at(-1)).toEqual({
    method: 'POST',
    path: '/uploads/draft-1/index',
    body: {
      configuration_ids: ['recursive-256-20', 'simple-512-30'],
      replace: false,
    },
  })
})

it('asks for confirmation before replacing a document', async () => {
  // The document appeared after this one was read.
  const calls = await chooseFile({ index: new Response(null, { status: 409 }) })
  const button = await screen.findByRole('button', { name: 'Index document' })
  await userEvent.click(button)
  const confirmation = await screen.findByLabelText(/Replace the document/)
  expect(button).toBeDisabled()
  await userEvent.click(confirmation)
  await userEvent.click(button)
  expect(calls.at(-1)!.body).toMatchObject({ replace: true })
})

it('warns about the documents that already have the same text', async () => {
  await chooseFile({
    upload: Response.json({
      ...DRAFT,
      similar_documents: [{ document_id: 'pets.md', similarity: 0.456 }],
    }),
  })
  expect(
    await screen.findByText(/46% of its fragments are already in/),
  ).toHaveTextContent('pets.md')
})

it('discards the document', async () => {
  const calls = await chooseFile()
  await userEvent.click(await screen.findByRole('button', { name: 'Discard' }))
  expect(screen.getByLabelText('Choose a file')).toBeInTheDocument()
  expect(calls.at(-1)).toMatchObject({
    method: 'DELETE',
    path: '/uploads/draft-1',
  })
})

it.each([
  [413, /over 20 MB/],
  [415, /type of file cannot be read/],
  [422, /no text that can be read/],
  [500, /could not be uploaded/],
])('explains why a file was rejected with %i', async (status, reason) => {
  await chooseFile({ upload: new Response(null, { status }) })
  expect(await screen.findByRole('alert')).toHaveTextContent(reason)
})
