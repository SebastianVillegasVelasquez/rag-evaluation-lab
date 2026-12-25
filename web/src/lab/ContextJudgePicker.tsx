import './ContextJudgePicker.css'

import { useId } from 'react'

import type { ContextJudge } from '../api/lab'
import { CONTEXT_JUDGES, JUDGE_NAMES } from './format'

type ContextJudgePickerProps = {
  title: string
  selected: ContextJudge
  onChange: (judge: ContextJudge) => void
}

export function ContextJudgePicker({
  title,
  selected,
  onChange,
}: ContextJudgePickerProps) {
  // The page can show two, and their options must not be mixed.
  const name = useId()
  return (
    <fieldset className="judge-picker">
      <legend className="label">{title}</legend>
      {CONTEXT_JUDGES.map((judge) => (
        <label key={judge}>
          <input
            type="radio"
            name={name}
            checked={judge === selected}
            onChange={() => onChange(judge)}
          />
          {JUDGE_NAMES[judge]}
        </label>
      ))}
    </fieldset>
  )
}
