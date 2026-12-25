import type { ReactNode } from 'react'

import { PageHeading } from '../components/PageHeading'
import { KeyForm } from './KeyForm'
import { useOperatorKey } from './operatorKey'

/** Shows the page only to someone who knows the operator key. */
export function OperatorGate({ children }: { children: ReactNode }) {
  const { key } = useOperatorKey()
  if (key) return children
  return (
    <>
      <PageHeading title="Only for the operator">
        This page shows or changes how the system works.
      </PageHeading>
      <KeyForm />
    </>
  )
}
