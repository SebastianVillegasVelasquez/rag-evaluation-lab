import '../components/field.css'
import './OperatorGate.css'

import { type ReactNode, type SubmitEvent, useRef, useState } from 'react'

import { ApiError, request } from '../api/request'
import { Button } from '../components/Button'
import { PageHeading } from '../components/PageHeading'
import { useOperatorKey } from './operatorKey'

/** Shows the page only to someone who knows the operator key. */
export function OperatorGate({ children }: { children: ReactNode }) {
  const { key } = useOperatorKey()
  return key ? children : <KeyForm />
}

function KeyForm() {
  const { setKey } = useOperatorKey()
  const [isChecking, setIsChecking] = useState(false)
  const [error, setError] = useState<string>()
  const input = useRef<HTMLInputElement>(null)

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const key = input.current!.value.trim()
    if (!key) return reject('Enter the operator key.')

    setIsChecking(true)
    try {
      await request('/operator', { operatorKey: key })
      setKey(key)
    } catch (error) {
      const isWrong = error instanceof ApiError && error.status === 401
      reject(
        isWrong
          ? 'That key was not accepted.'
          : 'The server did not answer. Try again.',
      )
    } finally {
      setIsChecking(false)
    }
  }

  function reject(message: string) {
    setError(message)
    input.current!.value = ''
    input.current!.focus()
  }

  return (
    <>
      <PageHeading title="Only for the operator">
        This page changes the documents that the answers come from.
      </PageHeading>
      <form
        className="key-form"
        onSubmit={(event) => void submit(event)}
        noValidate
      >
        <label className="label" htmlFor="operator-key">
          Operator key
        </label>
        <div className="field-row">
          <input
            ref={input}
            id="operator-key"
            type="password"
            autoComplete="off"
            aria-invalid={Boolean(error)}
            aria-describedby={error ? 'operator-key-error' : undefined}
          />
          <Button primary type="submit" disabled={isChecking}>
            {isChecking ? 'Checking' : 'Continue'}
          </Button>
        </div>
        {error && (
          <p
            id="operator-key-error"
            className="field-error caption"
            role="alert"
          >
            {error}
          </p>
        )}
      </form>
    </>
  )
}
