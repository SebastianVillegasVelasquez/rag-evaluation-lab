import '../components/field.css'
import './IngestionForm.css'

import { type SubmitEvent, useState } from 'react'

import { useConfigurations } from '../api/lab'
import {
  isActive,
  useFolder,
  useJobs,
  useStartIngestion,
} from '../api/operation'
import { ApiError } from '../api/request'
import { Button } from '../components/Button'
import { Checkbox } from '../components/Checkbox'
import { ConfigurationPicker } from '../components/ConfigurationPicker'

export function IngestionForm() {
  const configurations = useConfigurations()
  const jobs = useJobs()
  const folder = useFolder()
  const start = useStartIngestion()

  // Until the operator chooses, only the one that answers the visitors.
  const [chosenIds, setChosenIds] = useState<string[]>()
  const [deleteMissing, setDeleteMissing] = useState(false)

  if (configurations.isError || folder.isError) {
    return <p role="alert">The configurations did not load. Reload the page.</p>
  }
  if (!configurations.data || !folder.data) {
    return <p role="status">Reading the folder.</p>
  }

  const production = configurations.data.filter((item) => item.is_production)
  const selectedIds = chosenIds ?? production.map(({ id }) => id)
  const isBusy = start.isPending || jobs.data?.some(isActive)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    start.mutate(
      { configuration_ids: selectedIds, delete_missing: deleteMissing },
      // The progress is at the top of the page.
      { onSuccess: () => window.scrollTo({ top: 0 }) },
    )
  }

  return (
    <form className="ingestion-form" onSubmit={submit}>
      <p>
        The folder has {folder.data.supported_count} documents that can be read.
        Only the new and the modified ones are processed.
      </p>
      {folder.data.unsupported.length > 0 && (
        <p>Not supported: {folder.data.unsupported.join(', ')}.</p>
      )}
      <ConfigurationPicker
        configurations={configurations.data}
        selectedIds={selectedIds}
        onChange={setChosenIds}
      />
      <Checkbox isChecked={deleteMissing} onChange={setDeleteMissing}>
        Remove from the index the documents that left the folder
      </Checkbox>
      <Button
        primary
        type="submit"
        disabled={isBusy || !selectedIds.length || !folder.data.supported_count}
      >
        {isBusy ? 'A job is running' : 'Start ingestion'}
      </Button>
      {start.isError && (
        <p className="field-error caption" role="alert">
          {start.error instanceof ApiError && start.error.status === 409
            ? 'Another ingestion has not finished yet.'
            : 'The ingestion did not start. Try again.'}
        </p>
      )}
    </form>
  )
}
