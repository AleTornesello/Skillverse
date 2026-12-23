import { useId } from 'react'

interface ScanNumberFieldProps {
  label: string
  /** What an empty field means. */
  hint: string
  max: number
  value: string
  onChange: (value: string) => void
}

/** An optional whole number from 1 to `max`; the browser checks the range on submit. */
export function ScanNumberField({
  label,
  hint,
  max,
  value,
  onChange,
}: Readonly<ScanNumberFieldProps>) {
  const id = useId()

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        className="input"
        type="number"
        inputMode="numeric"
        min={1}
        max={max}
        step={1}
        placeholder={`1–${String(max)}`}
        aria-describedby={`${id}-hint`}
        value={value}
        onChange={(event) => {
          onChange(event.target.value)
        }}
      />
      <span id={`${id}-hint`} className="start-scan__hint">
        {hint}
      </span>
    </div>
  )
}
