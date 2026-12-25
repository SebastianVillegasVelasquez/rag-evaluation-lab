import './PreviewedChunks.css'

import { type Draft, type Preview, usePreview } from '../api/drafts'
import { Button } from '../components/Button'
import { ChunkCard } from '../components/ChunkCard'

type PreviewedChunksProps = { draft: Draft; configurationId: string }

export function PreviewedChunks({
  draft,
  configurationId,
}: PreviewedChunksProps) {
  const preview = usePreview(draft, configurationId)

  if (preview.isError) {
    return (
      <p role="alert">
        The fragments did not load.{' '}
        <Button onClick={() => void preview.refetch()}>Retry loading</Button>
      </p>
    )
  }
  if (!preview.data) return <p role="status">Cutting the document.</p>

  const { pages } = preview.data
  return (
    <>
      <Summary preview={pages[0]!} />
      <div
        className="previewed-chunks"
        role="region"
        aria-label="Fragments of the document"
        tabIndex={0}
      >
        {pages
          .flatMap((page) => page.chunks)
          .map(({ index, text, token_count, overlap, is_truncated }) => (
            <ChunkCard
              key={index}
              index={index}
              note={`${token_count} tokens${is_truncated ? ', too long' : ''}`}
            >
              {overlap > 0 && (
                <mark title="Also in the previous fragment">
                  {text.slice(0, overlap)}
                </mark>
              )}
              {text.slice(overlap)}
            </ChunkCard>
          ))}
        {preview.hasNextPage && (
          <Button
            disabled={preview.isFetchingNextPage}
            onClick={() => void preview.fetchNextPage()}
          >
            Show more fragments
          </Button>
        )}
      </div>
    </>
  )
}

function Summary({ preview }: { preview: Preview }) {
  const { chunk_count, average_tokens, truncated_count } = preview
  return (
    <div className="draft-note caption">
      <p className="muted">
        {chunk_count.toLocaleString('en')} fragments of {average_tokens} tokens
        on average, from {preview.min_tokens} to {preview.max_tokens}.
        Underlined text is also in the previous fragment.
      </p>
      {truncated_count > 0 && (
        <p className="previewed-truncated">
          {truncated_count} are too long for the embedding model, so a search
          cannot find what they say at the end.
        </p>
      )}
    </div>
  )
}
