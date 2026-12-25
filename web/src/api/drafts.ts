import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import { useOperatorRequest } from '../operator/useOperatorRequest'
import { type Job, useRefreshJobs } from './operation'
import type { components } from './schema'

type Schemas = components['schemas']
export type Draft = Schemas['DraftResponse']
export type Preview = Schemas['Preview']
export type FoundChunk = Schemas['FoundChunk']

const CHUNKS_PER_PAGE = 50

export function useUpload() {
  const operatorRequest = useOperatorRequest()
  return useMutation({
    mutationFn: (file: File) => {
      const body = new FormData()
      body.append('file', file)
      return operatorRequest<Draft>('/uploads', { method: 'POST', body })
    },
  })
}

/** The chunks of a draft, in several pages because there can be thousands. */
export function usePreview(draft: Draft, configurationId: string) {
  const operatorRequest = useOperatorRequest()
  return useInfiniteQuery({
    queryKey: ['preview', draft.id, configurationId],
    queryFn: ({ pageParam }) => {
      const parameters = new URLSearchParams({
        configuration_id: configurationId,
        offset: String(pageParam),
        limit: String(CHUNKS_PER_PAGE),
      })
      return operatorRequest<Preview>(
        `/uploads/${draft.id}/chunks?${parameters}`,
      )
    },
    initialPageParam: 0,
    getNextPageParam: ({ chunk_count }, _pages, offset) => {
      const next = offset + CHUNKS_PER_PAGE
      return next < chunk_count ? next : undefined
    },
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })
}

export function useDraftSearch(draft: Draft, configurationId: string) {
  const operatorRequest = useOperatorRequest()
  return useMutation({
    mutationFn: (question: string) =>
      operatorRequest<FoundChunk[]>(`/uploads/${draft.id}/search`, {
        method: 'POST',
        body: { configuration_id: configurationId, question },
      }),
  })
}

export function useIndexDraft(draft: Draft) {
  const operatorRequest = useOperatorRequest()
  const refreshJobs = useRefreshJobs()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { configuration_ids: string[]; replace: boolean }) =>
      operatorRequest<Job>(`/uploads/${draft.id}/index`, {
        method: 'POST',
        body,
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['folder'] })
      return refreshJobs()
    },
  })
}

export function useDiscardDraft() {
  const operatorRequest = useOperatorRequest()
  return useMutation({
    // If it fails nothing is lost: the draft expires on its own.
    mutationFn: (draft: Draft) =>
      operatorRequest(`/uploads/${draft.id}`, { method: 'DELETE' }),
  })
}
