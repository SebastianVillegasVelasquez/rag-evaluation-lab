import '../components/field.css'
import './FilePicker.css'

import type { ChangeEvent } from 'react'

import { type Draft, useUpload } from '../api/drafts'
import { ApiError } from '../api/request'

const REASONS: Record<number, string> = {
  413: 'That file is over 20 MB. Choose a smaller one.',
  415: 'That type of file cannot be read. Choose Markdown, Word or PDF.',
  422: 'That file has no text that can be read, or its name is not valid.',
}

export function FilePicker({ onRead }: { onRead: (draft: Draft) => void }) {
  const upload = useUpload()

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) upload.mutate(file, { onSuccess: onRead })
    // The same file can be chosen again after correcting it.
    event.target.value = ''
  }

  return (
    <div className="file-picker">
      <p>
        Choose a document to see how it would be cut and to search in it.
        Nothing is indexed until you say so.
      </p>
      <div>
        <input
          id="file"
          className="visually-hidden"
          type="file"
          accept=".md,.docx,.pdf"
          disabled={upload.isPending}
          aria-describedby="file-formats"
          onChange={choose}
        />
        <label className="button" htmlFor="file">
          {upload.isPending ? 'Reading the file' : 'Choose a file'}
        </label>
        <p id="file-formats" className="caption muted">
          Markdown, Word or PDF, up to 20 MB. A scanned PDF has no text.
        </p>
        {upload.isError && (
          <p className="field-error caption" role="alert">
            {(upload.error instanceof ApiError &&
              REASONS[upload.error.status]) ||
              'The file could not be uploaded. Try again.'}
          </p>
        )}
      </div>
    </div>
  )
}
