interface ScanQueryInputProps {
  id: string
  value: string
  onChange: (value: string) => void
  autoFocus?: boolean
}

// GitHub refuses longer searches.
const MAX_LENGTH = 256

/** The text of a GitHub code search. Its label comes from the form around it. */
export function ScanQueryInput({ id, value, onChange, autoFocus }: Readonly<ScanQueryInputProps>) {
  return (
    <input
      id={id}
      className="input scan-query-form__input"
      placeholder="path:.claude/agents extension:md"
      autoComplete="off"
      autoCapitalize="none"
      spellCheck={false}
      required
      maxLength={MAX_LENGTH}
      autoFocus={autoFocus}
      value={value}
      onChange={(event) => {
        onChange(event.target.value)
      }}
    />
  )
}
