import type { Evaluation } from '../api/lab'
import { ErrorNotice } from '../components/ErrorNotice'

const REASONS = {
  llm_quota: 'The language model refused more requests.',
  interrupted: 'It was interrupted.',
  setup_changed: 'The questions or the models changed after it was requested.',
  internal: 'Something failed. The console where it ran has the details.',
}

export function StoppedNotice({ evaluation }: { evaluation: Evaluation }) {
  const { id, configuration_id, answered_count, question_count } = evaluation
  return (
    <div className="lab-notice">
      <ErrorNotice
        title={`The evaluation of ${configuration_id} stopped at ${answered_count} of ${question_count} answers`}
      >
        {REASONS[evaluation.failure_reason ?? 'internal']} The finished answers
        are kept. Repeat it with <code className="code">--resume {id}</code> to
        continue.
      </ErrorNotice>
    </div>
  )
}
