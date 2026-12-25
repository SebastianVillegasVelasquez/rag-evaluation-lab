import '../components/field.css'
import './IndexForm.css'

import { type SubmitEvent, useState } from 'react'

import { type Draft, useIndexDraft } from '../api/drafts'
import type { Configuration } from '../api/lab'
import { ApiError } from '../api/request'
import { Button } from '../components/Button'
import { Checkbox } from '../components/Checkbox'
import { ConfigurationPicker } from '../components/ConfigurationPicker'

type IndexFormProps = {
  draft: Draft
  configurations: Configuration[]
  onIndexed: () => void
}

export function IndexForm({
  draft,
  configurations,
  onIndexed,
}: IndexFormProps) {
  const production = configurations.filter((item) => item.is_production)
  const [selectedIds, setSelectedIds] = useState(production.map(({ id }) => id))
  const [replace, setReplace] = useState(false)
  const index = useIndexDraft(draft)

  const errorStatus =
    index.error instanceof ApiError ? index.error.status : undefined
  // Someone else may have added it after this draft was read.
  const isReplacement = draft.replaces_existing || errorStatus === 409

  function submit(event: SubmitEvent) {
    event.preventDefault()
    index.mutate(
      { configuration_ids: selectedIds, replace },
      {
        onSuccess: () => {
          onIndexed()
          // The progress is at the top of the page.
          window.scrollTo({ top: 0 })
        },
      },
    )
  }

  return (
    <form className="index-form" onSubmit={submit}>
      <ConfigurationPicker
        configurations={configurations}
        selectedIds={selectedIds}
        onChange={setSelectedIds}
      />
      {isReplacement && (
        <Checkbox isChecked={replace} onChange={setReplace}>
          Replace the document that already has this name
        </Checkbox>
      )}
      <Button
        primary
        type="submit"
        disabled={
          index.isPending || !selectedIds.length || (isReplacement && !replace)
        }
      >
        Index document
      </Button>
      {index.isError && errorStatus !== 409 && (
        <p className="field-error caption" role="alert">
          {errorStatus === 404
            ? 'This draft has expired. Discard it and choose the file again.'
            : 'The document was not indexed. Try again.'}
        </p>
      )}
    </form>
  )
}
