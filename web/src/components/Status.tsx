import './Status.css'

import type { ReactNode } from 'react'

import type { Verdict } from '../api/lab'

type Kind = Verdict | 'none' | 'running'

/** Each status has its own shape, so that it does not depend on the colour. */
const ICONS: Record<Kind, ReactNode> = {
  pass: (
    <>
      <circle cx="8" cy="8" r="7.2" fill="currentColor" />
      <path d="M4.6 8.3l2.3 2.3 4.5-5" stroke="var(--ground)" />
    </>
  ),
  review: (
    <>
      <circle cx="8" cy="8" r="6.7" />
      <path d="M8 1.3a6.7 6.7 0 010 13.4z" fill="currentColor" />
    </>
  ),
  fail: <path d="M1.2 1.2h13.6v13.6H1.2zM4.8 4.8l6.4 6.4m0-6.4l-6.4 6.4" />,
  none: <circle cx="8" cy="8" r="6.7" strokeDasharray="2.6 2.2" />,
  running: (
    <>
      <circle cx="8" cy="8" r="6.7" />
      <path d="M8 4v4.4l2.8 1.8" />
    </>
  ),
}

const NAMES: Record<Kind, string> = {
  pass: 'Pass',
  review: 'Review',
  fail: 'Fail',
  none: 'No verdict',
  running: 'Running',
}

type StatusProps = {
  kind: Kind
  /** Instead of the usual word for this kind. */
  name?: string
}

export function Status({ kind, name = NAMES[kind] }: StatusProps) {
  return (
    <span className={`status status-${kind} label`}>
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        {ICONS[kind]}
      </svg>
      {name}
    </span>
  )
}
