import type { BrowseFilters, SortOption } from '../../lib/filters'
import { effectiveSort, SORT_OPTIONS } from '../../lib/filters'

interface SortSelectProps {
  filters: BrowseFilters
  onChange: (sort: SortOption | undefined) => void
}

const SORT_KEYS = Object.keys(SORT_OPTIONS) as SortOption[]

export function SortSelect({ filters, onChange }: Readonly<SortSelectProps>) {
  // "Best match" only means something while searching.
  const options = SORT_KEYS.filter((key) => key !== 'relevance' || filters.q)
  const defaultSort = filters.q ? 'relevance' : 'name'
  return (
    <label className="field">
      <span>Sort by</span>
      <select
        className="select"
        value={effectiveSort(filters)}
        onChange={(event) => {
          const sort = SORT_KEYS.find((key) => key === event.target.value)
          onChange(sort === defaultSort ? undefined : sort)
        }}
      >
        {options.map((key) => (
          <option key={key} value={key}>
            {SORT_OPTIONS[key]}
          </option>
        ))}
      </select>
    </label>
  )
}
