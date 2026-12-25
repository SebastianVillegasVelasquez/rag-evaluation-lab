import './ErrorNotice.css'

import type { ReactNode } from 'react'

type ErrorNoticeProps = {
  title: string
  children: ReactNode
  /** What the visitor can do about it. */
  action?: ReactNode
}

export function ErrorNotice({ title, children, action }: ErrorNoticeProps) {
  return (
    <div className="error-notice" role="alert">
      <div>
        <h2 className="label">{title}</h2>
        <p>{children}</p>
      </div>
      {action}
    </div>
  )
}
