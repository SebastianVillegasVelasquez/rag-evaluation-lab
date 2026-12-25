import type { Job } from '../api/operation'

/** The documents that had to be written or removed, in every configuration. */
export function countChanged({ counts }: Job): number {
  return counts.total - counts.unchanged - counts.skipped
}

export function describeJob(job: Job): string {
  const { failed } = job.counts
  const changed = countChanged(job)
  switch (job.status) {
    case 'queued':
      return `Job ${job.id} is waiting for its turn`
    case 'running':
      return 'Updating the index'
    case 'cancelled':
      return `Job ${job.id} was cancelled`
    case 'failed':
      return `Job ${job.id} stopped`
    case 'completed_with_errors':
      return `${changed - failed} of ${changed} changes done, ${failed} failed`
    case 'completed':
      if (!changed) return 'Nothing had changed'
      return changed === 1 ? '1 change done' : `All ${changed} changes done`
  }
}

/** The result in a few words, for the list of earlier jobs. */
export function summarizeJob({ status, counts }: Job): string {
  if (status === 'failed') return 'Stopped by an error'
  const parts = [
    [counts.new, 'new'],
    [counts.modified, 'modified'],
    [counts.unchanged, 'unchanged'],
    [counts.failed, 'failed'],
  ] as const
  const done = parts
    .filter(([amount]) => amount > 0)
    .map(([amount, name]) => `${amount} ${name}`)
  if (status === 'cancelled') done.push('cancelled')
  return done.join(', ') || 'No documents'
}
