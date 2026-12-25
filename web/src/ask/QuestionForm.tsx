import './QuestionForm.css'

import { type KeyboardEvent, type SubmitEvent, useRef, useState } from 'react'

import { Button } from '../components/Button'

type QuestionFormProps = {
  question: string
  isBusy: boolean
  onChange: (question: string) => void
  onAsk: (question: string) => void
}

export function QuestionForm({
  question,
  isBusy,
  onChange,
  onAsk,
}: QuestionFormProps) {
  const [isMissing, setIsMissing] = useState(false)
  const input = useRef<HTMLTextAreaElement>(null)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    const text = question.trim()
    setIsMissing(!text)
    if (text) onAsk(text)
    else input.current?.focus()
  }

  function submitWithEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter also confirms a character in some keyboards, such as Japanese.
    if (
      event.key !== 'Enter' ||
      event.shiftKey ||
      event.nativeEvent.isComposing
    )
      return
    event.preventDefault()
    event.currentTarget.form?.requestSubmit()
  }

  return (
    <form className="question-form" onSubmit={submit} noValidate>
      <label className="label" htmlFor="question">
        Question
      </label>
      <div className="question-row">
        <textarea
          ref={input}
          id="question"
          rows={2}
          value={question}
          disabled={isBusy}
          aria-invalid={isMissing}
          aria-describedby={isMissing ? 'question-error' : undefined}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={submitWithEnter}
        />
        <Button primary type="submit" disabled={isBusy}>
          {isBusy ? 'Working' : 'Ask'}
        </Button>
      </div>
      {isMissing && (
        <p id="question-error" className="question-error caption" role="alert">
          Write a question first.
        </p>
      )}
    </form>
  )
}
