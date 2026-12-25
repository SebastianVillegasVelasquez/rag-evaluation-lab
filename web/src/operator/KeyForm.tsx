import '../components/field.css'
import './KeyForm.css'

import { type SubmitEvent, useRef, useState } from 'react'

import { ApiError, request } from '../api/request'
import { Button } from '../components/Button'
import { useOperatorKey } from './operatorKey'

/** Asks for the operator key, and keeps it if the API accepts it. */
export function KeyForm() {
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
        <p id="operator-key-error" className="field-error caption" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
