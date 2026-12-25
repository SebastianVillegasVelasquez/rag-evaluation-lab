import './Splitter.css'

import { useState } from 'react'

import { countCutWords, cut, findStretches } from './split'

const TEXT =
  'In PostgreSQL, an UPDATE or DELETE of a row does not immediately remove the old version of the row. This approach is necessary to gain the benefits of multiversion concurrency control (MVCC, see Chapter 13): the row version must not be deleted while it is still potentially visible to other transactions. But eventually, an outdated or deleted row version is no longer of interest to any transaction.'

/** Lets the visitor cut a paragraph of the manual and see what happens to it. */
export function Splitter() {
  const [size, setSize] = useState(130)
  const [overlap, setOverlap] = useState(25)

  const pieces = cut(TEXT, size, overlap)
  const cutWords = countCutWords(TEXT, pieces)

  return (
    <div className="splitter">
      <div className="splitter-controls">
        <Range
          name="Fragment size"
          min={120}
          max={300}
          step={10}
          value={size}
          onChange={setSize}
        />
        <Range
          name="Overlap"
          min={0}
          max={60}
          step={5}
          value={overlap}
          onChange={setOverlap}
        />
        <div className="splitter-count" aria-live="polite">
          <p className="splitter-total">{pieces.length} fragments</p>
          <p className="caption muted">
            {cutWords > 0
              ? `${cutWords} of ${pieces.length - 1} cuts land inside a word. That is why the lab compares ways of cutting that look for the end of a paragraph, a sentence or a word.`
              : 'No cut lands inside a word with these values.'}
          </p>
        </div>
      </div>
      <div className="splitter-document">
        <p className="splitter-text">
          {findStretches(TEXT, pieces).map((stretch) => (
            <span
              key={stretch.start}
              className={stretch.pieces
                .map((piece, line) => `piece-${line}-${piece % 3}`)
                .join(' ')}
            >
              {pieces.map(
                (piece, index) =>
                  piece.start === stretch.start && (
                    <span key={index} className="splitter-id tag">
                      f{index + 1}
                    </span>
                  ),
              )}
              {stretch.text}
            </span>
          ))}
        </p>
        <p className="caption muted">
          A paragraph of the PostgreSQL 19 manual, cut at a fixed number of
          characters. Where two colours meet, the text is in both fragments.
        </p>
      </div>
    </div>
  )
}

type RangeProps = {
  name: string
  min: number
  max: number
  step: number
  value: number
  onChange: (value: number) => void
}

function Range({ name, value, onChange, ...limits }: RangeProps) {
  return (
    <label className="range">
      <span className="range-name">
        <span className="label">{name}</span>
        <span>{value} characters</span>
      </span>
      <input
        type="range"
        aria-label={name}
        aria-valuetext={`${value} characters`}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        {...limits}
      />
    </label>
  )
}
