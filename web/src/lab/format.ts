import type { ContextJudge, MetricScore } from '../api/lab'

export const METRIC_NAMES: Record<MetricScore['metric'], string> = {
  faithfulness: 'Faithfulness',
  answer_relevancy: 'Answer relevancy',
  context_precision: 'Context precision',
  context_recall: 'Context recall',
}

export const CONTEXT_JUDGES: ContextJudge[] = ['llm', 'ranges']

export const JUDGE_NAMES: Record<ContextJudge, string> = {
  llm: 'Language model',
  ranges: 'Ranges of the fragments',
}

export function isBelowThreshold({ margin }: MetricScore): boolean {
  return margin !== null && margin < 0
}

export function formatScore(score: number | null): string {
  return score === null ? 'Missing' : score.toFixed(2)
}

/** "+0.03" or "−0.12" */
export function formatMargin(margin: number): string {
  return `${margin < 0 ? '−' : '+'}${Math.abs(margin).toFixed(2)}`
}
