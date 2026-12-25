import { type Job, useJobs } from '../api/operation'
import { Button } from '../components/Button'
import { ErrorNotice } from '../components/ErrorNotice'
import { PageHeading } from '../components/PageHeading'
import { Section } from '../components/Section'
import { TryDocument } from '../draft/TryDocument'
import { formatDate } from '../format'
import { describeJob } from './describeJob'
import { DocumentTable } from './DocumentTable'
import { EarlierJobs } from './EarlierJobs'
import { IngestionForm } from './IngestionForm'
import { JobProgress } from './JobProgress'

export function IngestPage() {
  const jobs = useJobs()

  if (jobs.isError) {
    return (
      <>
        <PageHeading title="The jobs did not load">
          Running jobs are not affected.
        </PageHeading>
        <ErrorNotice
          title="No response from the server"
          action={
            <Button onClick={() => void jobs.refetch()}>Retry loading</Button>
          }
        >
          Check your connection, then try again.
        </ErrorNotice>
      </>
    )
  }
  if (!jobs.data) {
    return (
      <PageHeading title="Loading the jobs">
        <span role="status">Reading the latest job.</span>
      </PageHeading>
    )
  }

  const [latest, ...earlier] = jobs.data
  return (
    <>
      {latest ? (
        <LatestJob job={latest} />
      ) : (
        <PageHeading title="No ingestions yet">
          The answers and the evaluations need indexed documents.
        </PageHeading>
      )}
      <Section title="Update the index">
        <IngestionForm />
      </Section>
      <Section title="Try a document before indexing it">
        <TryDocument />
      </Section>
      {earlier.length > 0 && (
        <Section title="Earlier jobs">
          <EarlierJobs jobs={earlier} />
        </Section>
      )}
    </>
  )
}

function LatestJob({ job }: { job: Job }) {
  const { unchanged } = job.counts
  return (
    <>
      <PageHeading title={describeJob(job)}>
        Job {job.id}, {formatDate(job.created_at)}.{' '}
        {unchanged > 0 && `${unchanged} already up to date.`}
      </PageHeading>
      <JobProgress job={job} />
      <DocumentTable job={job} />
    </>
  )
}
