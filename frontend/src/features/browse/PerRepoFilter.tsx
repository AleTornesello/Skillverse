import { useId, useState } from 'react'

import { DEFAULT_PER_REPO, MAX_PER_REPO, parseCount } from '../../lib/filters'

interface PerRepoFilterProps {
  /** Items per repository, or `undefined` while the limit is off. */
  value: number | undefined
  onChange: (value: number | undefined) => void
}

/**
 * Turns the per-repository limit on or off. While it is on, results come in rounds where each
 * repository has at most `value` items, so one large repository can't fill a page.
 */
export function PerRepoFilter({ value, onChange }: Readonly<PerRepoFilterProps>) {
  const toggleId = useId()
  const countId = useId()
  const hintId = useId()
  // What is typed may be briefly empty or out of range; only valid numbers are applied.
  const [text, setText] = useState(String(value ?? DEFAULT_PER_REPO))
  const [lastValue, setLastValue] = useState(value)
  if (value !== lastValue) {
    setLastValue(value)
    if (value !== undefined) setText(String(value))
  }
  const enabled = value !== undefined
  const valid = parseCount(text, 1, MAX_PER_REPO) !== undefined

  return (
    <div className="field per-repo-filter">
      <span className="per-repo-filter__title" id={hintId}>
        Spread across projects
      </span>
      <div className="per-repo-filter__controls">
        <label className="checkbox" htmlFor={toggleId}>
          <input
            id={toggleId}
            type="checkbox"
            checked={enabled}
            aria-describedby={hintId}
            onChange={(event) => {
              onChange(event.target.checked ? DEFAULT_PER_REPO : undefined)
            }}
          />
          Limit items per project
        </label>
        {enabled && (
          <span className="per-repo-filter__count">
            <label htmlFor={countId}>Max per project</label>
            <input
              id={countId}
              className="input input--number"
              type="number"
              inputMode="numeric"
              min={1}
              max={MAX_PER_REPO}
              value={text}
              aria-invalid={valid ? undefined : true}
              onChange={(event) => {
                setText(event.target.value)
                const count = parseCount(event.target.value, 1, MAX_PER_REPO)
                if (count !== undefined) onChange(count)
              }}
            />
          </span>
        )}
      </div>
    </div>
  )
}
