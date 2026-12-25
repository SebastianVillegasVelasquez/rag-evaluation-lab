import './Section.css'

import type { ReactNode } from 'react'

type SectionProps = { title: ReactNode; children: ReactNode }

export function Section({ title, children }: SectionProps) {
  return (
    <section className="section">
      <h2>{title}</h2>
      {children}
    </section>
  )
}
