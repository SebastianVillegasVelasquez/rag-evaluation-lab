import './EarlierJobs.css'

import type { Job } from '../api/operation'
import { formatDate } from '../format'
import { summarizeJob } from './describeJob'

export function EarlierJobs({ jobs }: { jobs: Job[] }) {
  return (
    <table className="earlier-jobs">
      <thead className="label">
        <tr>
          <th scope="col">Job</th>
          <th scope="col">Date</th>
          <th scope="col">Result</th>
        </tr>
      </thead>
      <tbody>
        {jobs.map((job) => (
          <tr key={job.id}>
            <th scope="row">{job.id}</th>
            <td>{formatDate(job.created_at)}</td>
            <td>{summarizeJob(job)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
