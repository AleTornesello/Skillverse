import { useId } from 'react'

import { useCurrentUser } from '../../api/auth'
import { DebouncedTextInput } from '../../components/DebouncedTextInput'
import { ModelFamilyFilter } from '../../components/ModelFamilyFilter'
import {
  activeFilterCount,
  type BrowseFilters,
  isValidRepository,
  STAR_OPTIONS,
  UPDATED_OPTIONS,
  type UpdatedOption,
} from '../../lib/filters'
import { PerRepoFilter } from './PerRepoFilter'

interface FiltersPanelProps {
  id: string
  open: boolean
  filters: BrowseFilters
  onChange: (patch: Partial<BrowseFilters>, options?: { replace?: boolean }) => void
}

const UPDATED_KEYS = Object.keys(UPDATED_OPTIONS) as UpdatedOption[]
const STARS_FORMAT = new Intl.NumberFormat('en', { notation: 'compact' })

/** Every cleared advanced filter, for "Clear filters". */
const NO_FILTERS: Partial<BrowseFilters> = {
  favorites: undefined,
  model: undefined,
  repo: undefined,
  updated: undefined,
  stars: undefined,
  perRepo: undefined,
}

/** The advanced filters, inside the accordion opened by `FiltersTrigger`. */
export function FiltersPanel({ id, open, filters, onChange }: Readonly<FiltersPanelProps>) {
  const repoId = useId()
  const repoHintId = useId()
  const updatedId = useId()
  const starsId = useId()
  const favoritesId = useId()
  // Favorites need an account: the filter is only offered once signed in.
  const { data: user } = useCurrentUser()
  // A value typed into the URL that isn't a preset is still shown, so the select can't lie.
  const starOptions = [...STAR_OPTIONS, ...(filters.stars ? [filters.stars] : [])]
    .filter((value, index, all) => all.indexOf(value) === index)
    .sort((a, b) => a - b)
  const count = activeFilterCount(filters)

  return (
    <section id={id} className="filters-panel surface" hidden={!open} aria-label="Advanced filters">
      <div className="filters-panel__fields">
        {user && (
          <div className="field">
            <label className="checkbox" htmlFor={favoritesId}>
              <input
                id={favoritesId}
                type="checkbox"
                checked={Boolean(filters.favorites)}
                onChange={(event) => {
                  onChange({ favorites: event.target.checked || undefined })
                }}
              />
              Only my favorites
            </label>
          </div>
        )}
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
        <div className="field">
          <label htmlFor={starsId}>Project stars</label>
          <select
            id={starsId}
            className="select"
            value={filters.stars ?? ''}
            onChange={(event) => {
              const stars = Number(event.target.value)
              onChange({ stars: stars > 0 ? stars : undefined })
            }}
          >
            <option value="">Any number</option>
            {starOptions.map((stars) => (
              <option key={stars} value={stars}>
                ★ {STARS_FORMAT.format(stars)} or more
              </option>
            ))}
          </select>
        </div>
        <PerRepoFilter
          value={filters.perRepo}
          onChange={(perRepo) => {
            onChange({ perRepo })
          }}
        />
      </div>
      {count > 0 && (
        <button
          type="button"
          className="btn btn--ghost filters-panel__clear"
          onClick={() => {
            onChange(NO_FILTERS)
          }}
        >
          Clear filters
        </button>
      )}
    </section>
  )
}
