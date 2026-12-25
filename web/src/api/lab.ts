import { useQuery } from '@tanstack/react-query'

import { request } from './request'
import type { components } from './schema'

type Schemas = components['schemas']
export type Configuration = Schemas['ConfigurationResponse']
export type Evaluation = Schemas['EvaluationResponse']
export type EvaluatedAnswer = Schemas['AnswerResponse']
export type MetricScore = Schemas['MetricResponse']
export type Verdict = NonNullable<Evaluation['verdict']>

const REFRESH_WHILE_RUNNING_MS = 5000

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
      state.data?.some(({ status }) => status === 'running') &&
      REFRESH_WHILE_RUNNING_MS,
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
