import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useOperatorKey } from '../operator/operatorKey'
import { ApiError, request } from './request'
import type { components } from './schema'

type Schemas = components['schemas']
export type Job = Schemas['JobResponse']
export type JobDocument = Schemas['JobDocumentResponse']
type Folder = Schemas['FolderResponse']
type IngestionRequest = Schemas['IngestionRequest']

const REFRESH_WHILE_ACTIVE_MS = 2000

export function isActive({ status }: Job): boolean {
  return status === 'queued' || status === 'running'
}

/** Calls the API as the operator, whose key is asked again if it is rejected. */
function useOperatorRequest(): typeof request {
  const { key, setKey } = useOperatorKey()
  return async (path, options) => {
    try {
      return await request(path, { ...options, operatorKey: key })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setKey(undefined)
      throw error
    }
  }
}

export function useFolder() {
  const operatorRequest = useOperatorRequest()
  return useQuery({
    queryKey: ['folder'],
    queryFn: () => operatorRequest<Folder>('/folder'),
  })
}

export function useJobs() {
  const operatorRequest = useOperatorRequest()
  return useQuery({
    queryKey: ['jobs'],
    queryFn: () => operatorRequest<Job[]>('/jobs'),
    refetchInterval: ({ state }) =>
      state.data?.some(isActive) && REFRESH_WHILE_ACTIVE_MS,
  })
}

export function useJobDocuments(job: Job) {
  const operatorRequest = useOperatorRequest()
  return useQuery({
    // The status makes it read them one last time when the job ends.
    queryKey: ['job-documents', job.id, job.status],
    queryFn: () => operatorRequest<JobDocument[]>(`/jobs/${job.id}/documents`),
    placeholderData: (previous, query) =>
      query?.queryKey[1] === job.id ? previous : undefined,
    refetchInterval: isActive(job) && REFRESH_WHILE_ACTIVE_MS,
  })
}

export function useStartIngestion() {
  const operatorRequest = useOperatorRequest()
  const refreshJobs = useRefreshJobs()
  return useMutation({
    mutationFn: (body: IngestionRequest) =>
      operatorRequest<Job>('/ingestions', { method: 'POST', body }),
    onSettled: refreshJobs,
  })
}

export function useJobAction(job: Job, action: 'cancel' | 'retry') {
  const operatorRequest = useOperatorRequest()
  const refreshJobs = useRefreshJobs()
  return useMutation({
    mutationFn: () =>
      operatorRequest<Job>(`/jobs/${job.id}/${action}`, { method: 'POST' }),
    onSettled: refreshJobs,
  })
}

function useRefreshJobs() {
  const client = useQueryClient()
  return () => client.invalidateQueries({ queryKey: ['jobs'] })
}
