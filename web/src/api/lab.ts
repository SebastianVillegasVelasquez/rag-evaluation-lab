import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useOperatorRequest } from '../operator/useOperatorRequest'
import { isActive } from './operation'
import { request } from './request'
import type { components } from './schema'

type Schemas = components['schemas']
export type Configuration = Schemas['ConfigurationResponse']
export type Evaluation = Schemas['EvaluationResponse']
export type EvaluatedAnswer = Schemas['AnswerResponse']
export type MetricScore = Schemas['MetricResponse']
type GoldenSet = Schemas['GoldenSetResponse']
type EvaluationRequest = Schemas['EvaluationRequest']
export type ContextJudge = Evaluation['context_judge']
export type Verdict = NonNullable<Evaluation['verdict']>

const REFRESH_WHILE_ACTIVE_MS = 5000

export function useConfigurations() {
  return useQuery({
    queryKey: ['configurations'],
    queryFn: () => request<Configuration[]>('/configurations'),
  })
}

export function useEvaluations() {
  return useQuery({
    queryKey: ['evaluations'],
    queryFn: () => request<Evaluation[]>('/evaluations'),
    refetchInterval: ({ state }) =>
      state.data?.some(isActive) && REFRESH_WHILE_ACTIVE_MS,
  })
}

export function useAnswers(evaluation: Evaluation) {
  return useQuery({
    // An evaluation that is resumed ends again, with other answers.
    queryKey: ['answers', evaluation.id, evaluation.finished_at],
    queryFn: () =>
      request<EvaluatedAnswer[]>(`/evaluations/${evaluation.id}/answers`),
  })
}

export function useGoldenSet() {
  return useQuery({
    queryKey: ['golden-set'],
    queryFn: () => request<GoldenSet>('/golden-set'),
  })
}

export function useStartEvaluations() {
  const operatorRequest = useOperatorRequest()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: EvaluationRequest) =>
      operatorRequest<Evaluation[]>('/evaluations', { method: 'POST', body }),
    onSettled: () => client.invalidateQueries({ queryKey: ['evaluations'] }),
  })
}

export function useEvaluationAction(
  evaluation: Evaluation,
  action: 'cancel' | 'retry',
) {
  const operatorRequest = useOperatorRequest()
  const client = useQueryClient()
  return useMutation({
    mutationFn: () =>
      operatorRequest<Evaluation>(`/evaluations/${evaluation.id}/${action}`, {
        method: 'POST',
      }),
    onSettled: () => client.invalidateQueries({ queryKey: ['evaluations'] }),
  })
}
