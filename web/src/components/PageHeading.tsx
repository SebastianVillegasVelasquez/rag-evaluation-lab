import './PageHeading.css'

import type { ReactNode } from 'react'

type PageHeadingProps = { title: string; children: ReactNode }

export function PageHeading({ title, children }: PageHeadingProps) {
  return (
    <div className="page-heading">
      <h1>{title}</h1>
      <p className="muted">{children}</p>
    </div>
  )
}
