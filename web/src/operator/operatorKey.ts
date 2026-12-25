import { createContext, useContext } from 'react'

type OperatorKey = {
  /** Undefined until the operator writes the right one. */
  key?: string
  setKey: (key?: string) => void
}

export const OperatorKeyContext = createContext<OperatorKey>({
  setKey: () => undefined,
})

export function useOperatorKey() {
  return useContext(OperatorKeyContext)
}
