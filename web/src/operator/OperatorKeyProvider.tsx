import { type ReactNode, useState } from 'react'

import { OperatorKeyContext } from './operatorKey'

/** Keeps the key only in memory: it is asked again when the page is reloaded. */
export function OperatorKeyProvider({ children }: { children: ReactNode }) {
  const [key, setKey] = useState<string>()
  return (
    <OperatorKeyContext value={{ key, setKey }}>{children}</OperatorKeyContext>
  )
}
