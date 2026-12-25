import { useQuery } from '@tanstack/react-query'

import type { components } from './schema'

type Schemas = components['schemas']
export type Configuration = Schemas['ConfigurationResponse']
export type Evaluation = Schemas['EvaluationResponse']
export type EvaluatedAnswer = Schemas['AnswerResponse']
export type MetricScore = Schemas['MetricResponse']
export type Verdict = NonNullable<Evaluation['verdict']>

const REFRESH_WHILE_RUNNING_MS = 5000

async function getJson<Result>(path: string): Promise<Result> {
  const response = await fetch(`/api/v1${path}`)
  if (!response.ok) {
    throw new Error(`The API answered with status ${response.status}`)
  }
  return response.json()
}

export function useConfigurations() {
  return useQuery({
    queryKey: ['configurations'],
    queryFn: () => getJson<Configuration[]>('/configurations'),
  })
}

export function useEvaluations() {
  return useQuery({
    queryKey: ['evaluations'],
    queryFn: () => getJson<Evaluation[]>('/evaluations'),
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
      getJson<EvaluatedAnswer[]>(`/evaluations/${evaluation.id}/answers`),
  })
}
