import './DocumentTable.css'

import {
  isActive,
  type Job,
  type JobDocument,
  useJobDocuments,
} from '../api/operation'
import { Status } from '../components/Status'

const CHANGES = {
  new: 'New',
  modified: 'Modified',
  unchanged: 'None',
  deleted: 'Not in the folder',
}

const REASONS: Record<string, string> = {
  missing_file: 'The file is no longer in the folder.',
  unreadable: 'The file is damaged, or it is not valid UTF-8.',
  without_text: 'The file has no text.',
  unsupported_format: 'This type of file cannot be read.',
}

/** What the job did with every document that was not up to date. */
export function DocumentTable({ job }: { job: Job }) {
  const documents = useJobDocuments(job)

  if (documents.isError) {
    return <p role="alert">The documents of this job did not load.</p>
  }
  if (!documents.data?.length) return null
  return (
    <table className="documents">
      <thead className="label">
        <tr>
          <th scope="col">Document</th>
          <th scope="col">Configuration</th>
          <th scope="col">Change</th>
          <th scope="col">Status</th>
          <th scope="col">Fragments</th>
        </tr>
      </thead>
      <tbody>
        {documents.data.map((document) => (
          <tr key={`${document.document_id} ${document.configuration_id}`}>
            <th scope="row" className="documents-name code">
              {document.document_id}
            </th>
            <td className="code">{document.configuration_id}</td>
            <td>{document.change ? CHANGES[document.change] : '–'}</td>
            <td>
              <DocumentStatus document={document} isWaiting={isActive(job)} />
            </td>
            <td>{document.chunk_count ?? '–'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

type DocumentStatusProps = { document: JobDocument; isWaiting: boolean }

function DocumentStatus({ document, isWaiting }: DocumentStatusProps) {
  switch (document.status) {
    case 'indexed':
    case 'unchanged':
      return <Status kind="pass" name="Indexed" />
    case 'deleted':
      return <Status kind="pass" name="Removed" />
    case 'pending':
      return isWaiting ? (
        <Status kind="running" name="Waiting" />
      ) : (
        <Status kind="none" name="Not done" />
      )
    case 'skipped':
      return (
        <>
          <Status kind="none" name="Skipped" />
          <Reason document={document} />
        </>
      )
    case 'failed':
      return (
        <>
          <Status kind="fail" name="Failed" />
          <Reason document={document} />
        </>
      )
  }
}

function Reason({ document }: { document: JobDocument }) {
  const { error_code, error_message } = document
  if (!error_code) return null
  return (
    <span className="documents-reason caption">
      {REASONS[error_code] ?? error_message}
    </span>
  )
}
