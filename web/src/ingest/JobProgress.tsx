import './JobProgress.css'

import { isActive, type Job, useJobAction } from '../api/operation'
import { Button } from '../components/Button'
import { ErrorNotice } from '../components/ErrorNotice'

const REASONS: Record<string, string> = {
  empty_folder: 'The folder has no documents. The index did not change.',
  interrupted: 'The server was restarted.',
}

/** How far the job is, and what the operator can do about it. */
export function JobProgress({ job }: { job: Job }) {
  const cancel = useJobAction(job, 'cancel')
  const retry = useJobAction(job, 'retry')
  const { total, pending } = job.counts

  const retryButton = (
    <Button disabled={retry.isPending} onClick={() => retry.mutate()}>
      Retry
    </Button>
  )

  return (
    <div className="job-progress">
      {isActive(job) && (
        <div className="job-bar">
          <div>
            <p role="status">
              {total
                ? `${total - pending} of ${total} finished`
                : 'Looking for changes'}
            </p>
            {total > 0 && (
              <progress
                aria-label={`Job ${job.id}`}
                value={total - pending}
                max={total}
              />
            )}
          </div>
          <Button
            disabled={cancel.isPending || job.cancel_requested}
            onClick={() => cancel.mutate()}
          >
            {job.cancel_requested ? 'Cancelling' : 'Cancel job'}
          </Button>
        </div>
      )}
      {job.status === 'cancelled' && (
        <p>What it had already indexed is kept.</p>
      )}
      {job.status === 'completed_with_errors' && (
        <div className="job-bar">
          <p>
            The documents that failed keep their previous version in the index,
            if they had one.
          </p>
          {retryButton}
        </div>
      )}
      {job.status === 'failed' && (
        <ErrorNotice title="The job did not finish" action={retryButton}>
          {REASONS[job.error_code ?? ''] ?? job.error_message}
        </ErrorNotice>
      )}
      {(cancel.isError || retry.isError) && (
        <p className="job-error caption" role="alert">
          It could not be done. The job may have changed in the meantime.
        </p>
      )}
    </div>
  )
}
