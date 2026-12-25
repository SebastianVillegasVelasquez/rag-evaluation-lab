import { type Evaluation, useEvaluationAction } from '../api/lab'
import { isActive } from '../api/operation'
import { useOperatorKey } from '../operator/operatorKey'

/** Lets the operator cancel an evaluation, or complete what it is missing. */
export function EvaluationAction({ evaluation }: { evaluation: Evaluation }) {
  const { key } = useOperatorKey()
  const cancel = useEvaluationAction(evaluation, 'cancel')
  const retry = useEvaluationAction(evaluation, 'retry')
  const { configuration_id, status, in_background, cancel_requested } =
    evaluation

  // One that runs in a console is cancelled there.
  if (!key || status === 'completed') return null
  if (isActive(evaluation) && !in_background) return null

  // It is still marked as requested after it ends.
  const isCancelling = isActive(evaluation) && cancel_requested
  const [name, action] = isActive(evaluation)
    ? ['Cancel', cancel]
    : ['Complete what is missing', retry]
  return (
    <>
      <button
        type="button"
        className="caption"
        aria-label={`${name}: ${configuration_id}`}
        disabled={action.isPending || isCancelling}
        onClick={() => action.mutate()}
      >
        {isCancelling ? 'Cancelling' : name}
      </button>
      {action.isError && (
        <p className="caption" role="alert">
          It was not possible. The questions or the models may have changed.
        </p>
      )}
    </>
  )
}
