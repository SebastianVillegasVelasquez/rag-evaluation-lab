import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useOperatorRequest } from '../operator/useOperatorRequest'
import { isActive } from './operation'
import type { components } from './schema'

type Schemas = components['schemas']
export type Usage = Schemas['Usage']
export type IndexHealth = Schemas['IndexHealthResponse']
export type Check = Schemas['Check']

const REFRESH_WHILE_CHECKING_MS = 2000

export function useUsage(days: number) {
  const operatorRequest = useOperatorRequest()
  return useQuery({
    queryKey: ['usage', days],
    queryFn: () => operatorRequest<Usage>(`/usage?days=${days}`),
    // The previous period stays until the new one arrives.
    placeholderData: (previous) => previous,
  })
}

export function isChecking({ last_check }: IndexHealth): boolean {
  return last_check !== null && isActive(last_check)
}

export function useIndexHealth() {
  const operatorRequest = useOperatorRequest()
  return useQuery({
    queryKey: ['index-health'],
    queryFn: () => operatorRequest<IndexHealth>('/index-health'),
    refetchInterval: ({ state }) =>
      state.data && isChecking(state.data) && REFRESH_WHILE_CHECKING_MS,
  })
}

export function useCheckIndex() {
  const operatorRequest = useOperatorRequest()
  const client = useQueryClient()
  return useMutation({
    mutationFn: () =>
      operatorRequest<IndexHealth>('/index-health/checks', { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: ['index-health'] }),
  })
}
