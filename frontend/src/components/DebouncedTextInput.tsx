import { useEffect, useState, type InputHTMLAttributes } from 'react'

/** Wait after the last keystroke before applying what was typed. */
export const TYPING_DELAY_MS = 300

interface DebouncedTextInputProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  'value' | 'onChange'
> {
  value: string
  onChange: (value: string) => void
  /** Text that fails is shown as invalid and not applied. */
  isValid?: (value: string) => boolean
}

/**
 * A text input that applies its value once the user stops typing, so each keystroke doesn't
 * trigger a request. It follows `value` when that changes from outside (e.g. "clear filters").
 */
export function DebouncedTextInput({
  value,
  onChange,
  isValid = () => true,
  ...inputProps
}: Readonly<DebouncedTextInputProps>) {
  const [text, setText] = useState(value)
  const [lastValue, setLastValue] = useState(value)
  const [lastSent, setLastSent] = useState(value)
  if (value !== lastValue) {
    setLastValue(value)
    // Our own update coming back must not overwrite what was typed since.
    if (value !== lastSent) setText(value)
  }

  const trimmed = text.trim()
  const valid = trimmed === '' || isValid(trimmed)

  useEffect(() => {
    if (!valid || trimmed === value) return undefined
    const timer = setTimeout(() => {
      setLastSent(trimmed)
      onChange(trimmed)
    }, TYPING_DELAY_MS)
    return () => {
      clearTimeout(timer)
    }
  }, [trimmed, valid, value, onChange])

  return (
    <input
      {...inputProps}
      value={text}
      aria-invalid={valid ? undefined : true}
      onChange={(event) => {
        setText(event.target.value)
      }}
    />
  )
}
