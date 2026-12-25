import recorded from './recorded.json'

/** Real results of this system, written by `rag_system.record_landing`. */
export const { question_count, results, journey } = recorded

/** Without a time, a date is read as UTC and can show the previous day. */
export const recorded_on = `${recorded.recorded_on}T00:00`

export type Result = (typeof results)[number]
export type JourneyFragment = (typeof journey.fragments)[number]

/** "14 of 30" says more than "0.47" to someone who does not know the metric. */
export function countQuestions(share: number): number {
  return Math.round(share * question_count)
}
