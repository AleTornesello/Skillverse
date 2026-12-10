import { useId } from 'react'

import { DebouncedTextInput } from '../../components/DebouncedTextInput'
import { ModelFamilyFilter } from '../../components/ModelFamilyFilter'
import {
  activeFilterCount,
  type BrowseFilters,
  isValidRepository,
  UPDATED_OPTIONS,
  type UpdatedOption,
} from '../../lib/filters'

interface FiltersPanelProps {
  id: string
  open: boolean
  filters: BrowseFilters
  onChange: (patch: Partial<BrowseFilters>, options?: { replace?: boolean }) => void
}

const UPDATED_KEYS = Object.keys(UPDATED_OPTIONS) as UpdatedOption[]

/** The advanced filters, inside the accordion opened by `FiltersTrigger`. */
export function FiltersPanel({ id, open, filters, onChange }: Readonly<FiltersPanelProps>) {
  const repoId = useId()
  const repoHintId = useId()
  const updatedId = useId()
  const count = activeFilterCount(filters)

  return (
    <section id={id} className="filters-panel surface" hidden={!open} aria-label="Advanced filters">
      <div className="filters-panel__fields">
        <ModelFamilyFilter
          value={filters.model}
          onChange={(model) => {
            onChange({ model })
          }}
        />
        <div className="field">
          <label htmlFor={repoId}>Repository</label>
          <DebouncedTextInput
            id={repoId}
            className="input"
            placeholder="owner or owner/name"
            autoComplete="off"
            spellCheck={false}
            aria-describedby={repoHintId}
            value={filters.repo ?? ''}
            isValid={isValidRepository}
            onChange={(repo) => {
              onChange({ repo: repo || undefined }, { replace: true })
            }}
          />
          <span id={repoHintId} className="visually-hidden">
            A GitHub owner, like acme, or a repository, like acme/tools
          </span>
        </div>
        <div className="field">
          <label htmlFor={updatedId}>Last updated</label>
          <select
            id={updatedId}
            className="select"
            value={filters.updated ?? ''}
            onChange={(event) => {
              onChange({ updated: UPDATED_KEYS.find((key) => key === event.target.value) })
            }}
          >
            <option value="">Any time</option>
            {UPDATED_KEYS.map((key) => (
              <option key={key} value={key}>
                {UPDATED_OPTIONS[key]}
              </option>
            ))}
          </select>
        </div>
      </div>
      {count > 0 && (
        <button
          type="button"
          className="btn btn--ghost filters-panel__clear"
          onClick={() => {
            onChange({ model: undefined, repo: undefined, updated: undefined })
          }}
        >
          Clear filters
        </button>
      )}
    </section>
  )
}
