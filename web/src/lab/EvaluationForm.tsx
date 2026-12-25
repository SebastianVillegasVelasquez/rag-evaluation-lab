import '../components/field.css'
import './EvaluationForm.css'

import { type SubmitEvent, useState } from 'react'

import {
  type Configuration,
  type ContextJudge,
  useGoldenSet,
  useStartEvaluations,
} from '../api/lab'
import { ApiError } from '../api/request'
import { Button } from '../components/Button'
import { ConfigurationPicker } from '../components/ConfigurationPicker'
import { ContextJudgePicker } from './ContextJudgePicker'
import { KeyForm } from '../operator/KeyForm'
import { useOperatorKey } from '../operator/operatorKey'

type EvaluationFormProps = { configurations: Configuration[] }

/** Starts evaluations, after saying what they cost. */
export function EvaluationForm({ configurations }: EvaluationFormProps) {
  const { key } = useOperatorKey()
  const goldenSet = useGoldenSet()
  const start = useStartEvaluations()

  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [judge, setJudge] = useState<ContextJudge>('llm')
  // Empty means all the questions.
  const [limit, setLimit] = useState('')

  if (!key) {
    return (
      <>
        <p className="evaluation-key">
          Only the operator can start one, because it spends quota of the
          language model.
        </p>
        <KeyForm />
      </>
    )
  }
  if (goldenSet.isError) {
    return <p role="alert">The questions did not load. Reload the page.</p>
  }
  if (!goldenSet.data) return <p role="status">Reading the questions.</p>

  const { question_count, llm_calls_per_question } = goldenSet.data
  const questions = limit ? Number(limit) : question_count
  const calls = selectedIds.length * questions * llm_calls_per_question[judge]
  const isValid =
    Number.isInteger(questions) && questions >= 1 && questions <= question_count

  function submit(event: SubmitEvent) {
    event.preventDefault()
    start.mutate(
      {
        configuration_ids: selectedIds,
        question_limit: questions,
        context_judge: judge,
      },
      {
        onSuccess: () => {
          setSelectedIds([])
          // The progress is in the table.
          window.scrollTo({ top: 0 })
        },
      },
    )
  }

  return (
    <form className="evaluation-form" onSubmit={submit} noValidate>
      <ConfigurationPicker
        configurations={configurations}
        selectedIds={selectedIds}
        onChange={setSelectedIds}
      />
      <ContextJudgePicker
        title="Who judges the context"
        selected={judge}
        onChange={setJudge}
      />
      <div>
        <label className="label" htmlFor="question-limit">
          Questions, from 1 to {question_count}
        </label>
        <div className="field-row">
          <input
            id="question-limit"
            type="number"
            min={1}
            max={question_count}
            placeholder={String(question_count)}
            value={limit}
            aria-invalid={!isValid}
            onChange={(event) => setLimit(event.target.value)}
          />
        </div>
      </div>
      <p role="status">
        {selectedIds.length === 0
          ? 'Choose at least one configuration.'
          : isValid &&
            `About ${calls.toLocaleString('en')} calls to the language model.`}
      </p>
      <Button
        primary
        type="submit"
        disabled={start.isPending || !isValid || !selectedIds.length}
      >
        {start.isPending ? 'Starting' : 'Start evaluation'}
      </Button>
      {start.isError && (
        <p className="field-error caption" role="alert">
          {explain(start.error)}
        </p>
      )}
    </form>
  )
}

function explain(error: Error): string {
  const status = error instanceof ApiError && error.status
  if (status === 409) return 'One of them is already being evaluated.'
  if (status === 422) {
    return 'One of them is not indexed yet. Index it in the Ingest page.'
  }
  return 'The evaluation did not start. Try again.'
}
