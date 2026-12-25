import './ConfigurationPicker.css'

import type { Configuration } from '../api/lab'
import { Checkbox } from './Checkbox'

type ConfigurationPickerProps = {
  configurations: Configuration[]
  selectedIds: string[]
  onChange: (selectedIds: string[]) => void
}

export function ConfigurationPicker({
  configurations,
  selectedIds,
  onChange,
}: ConfigurationPickerProps) {
  function toggle(id: string, isSelected: boolean) {
    const others = selectedIds.filter((selectedId) => selectedId !== id)
    onChange(isSelected ? [...others, id] : others)
  }

  return (
    <fieldset className="configuration-picker">
      <legend className="label">Configurations</legend>
      {configurations.map(({ id, is_production }) => (
        <Checkbox
          key={id}
          isChecked={selectedIds.includes(id)}
          onChange={(isSelected) => toggle(id, isSelected)}
        >
          <span className="code">{id}</span>
          {is_production && <span className="caption">production</span>}
        </Checkbox>
      ))}
    </fieldset>
  )
}
