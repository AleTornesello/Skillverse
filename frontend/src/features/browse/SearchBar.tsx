import { useId } from 'react'

import { DebouncedTextInput } from '../../components/DebouncedTextInput'

interface SearchBarProps {
  label: string
  placeholder: string
  value: string
  onChange: (value: string) => void
}

export function SearchBar({ label, placeholder, value, onChange }: Readonly<SearchBarProps>) {
  const id = useId()
  return (
    <search className="search-bar">
      <label htmlFor={id} className="visually-hidden">
        {label}
      </label>
      <svg className="search-bar__icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
        <path d="M16 16l4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
      <DebouncedTextInput
        id={id}
        type="search"
        className="input search-bar__input"
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
        value={value}
        onChange={onChange}
      />
    </search>
  )
}
