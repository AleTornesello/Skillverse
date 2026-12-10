import type { ModelFamily } from '../api/catalog'
import { MODEL_FAMILIES, MODEL_FAMILY_LABELS } from '../lib/catalog'

interface ModelFamilyFilterProps {
  value: ModelFamily | undefined
  onChange: (value: ModelFamily | undefined) => void
}

export function ModelFamilyFilter({ value, onChange }: ModelFamilyFilterProps) {
  return (
    <label className="filter">
      Made for
      <select
        value={value ?? ''}
        onChange={(event) => {
          onChange(MODEL_FAMILIES.find((family) => family === event.target.value))
        }}
      >
        <option value="">All models</option>
        {MODEL_FAMILIES.map((family) => (
          <option key={family} value={family}>
            {MODEL_FAMILY_LABELS[family]}
          </option>
        ))}
      </select>
    </label>
  )
}
