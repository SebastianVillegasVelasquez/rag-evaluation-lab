import type { Configuration, Evaluation } from '../api/lab'

/** A configuration and what is known of its quality. */
export type Row = {
  configuration: Configuration
  /** The last one, even if it has not finished. */
  latest?: Evaluation
  /** The last one with results. */
  finished?: Evaluation
}

export function hasFinished({ status }: Evaluation): boolean {
  return status === 'completed' || status === 'incomplete'
}

/** The evaluations must come with the most recent one first. */
export function buildRows(
  configurations: Configuration[],
  evaluations: Evaluation[],
): Row[] {
  return configurations.map((configuration) => {
    const own = evaluations.filter(
      (evaluation) => evaluation.configuration_id === configuration.id,
    )
    return { configuration, latest: own[0], finished: own.find(hasFinished) }
  })
}

/** Scores are comparable if the questions and the judge were the same. */
export function areComparable(one: Evaluation, other: Evaluation): boolean {
  return (
    one.golden_set_version === other.golden_set_version &&
    one.question_count === other.question_count &&
    one.llm_model === other.llm_model
  )
}

/** The evaluations that show how a configuration changed, the oldest first. */
export function findHistory(
  latest: Evaluation,
  evaluations: Evaluation[],
): Evaluation[] {
  return evaluations
    .filter(
      (evaluation) =>
        evaluation.configuration_id === latest.configuration_id &&
        hasFinished(evaluation) &&
        areComparable(evaluation, latest),
    )
    .reverse()
}
