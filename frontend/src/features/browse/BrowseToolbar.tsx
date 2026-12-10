import { type ReactNode, useId, useState } from 'react'

import { activeFilterCount, type BrowseFilters } from '../../lib/filters'
import { FiltersPanel } from './FiltersPanel'
import { FiltersTrigger } from './FiltersTrigger'
import { SearchBar } from './SearchBar'

interface BrowseToolbarProps {
  searchLabel: string
  searchPlaceholder: string
  filters: BrowseFilters
  onChange: (patch: Partial<BrowseFilters>, options?: { replace?: boolean }) => void
  /** Extra controls next to the search bar, such as the sort order. */
  children?: ReactNode
}

/** Search bar plus the advanced filters accordion, closed by default. */
export function BrowseToolbar({
  searchLabel,
  searchPlaceholder,
  filters,
  onChange,
  children,
}: Readonly<BrowseToolbarProps>) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  return (
    <div className="browse-toolbar">
      <div className="browse-toolbar__row">
        <SearchBar
          label={searchLabel}
          placeholder={searchPlaceholder}
          value={filters.q ?? ''}
          onChange={(q) => {
            onChange({ q: q || undefined }, { replace: true })
          }}
        />
        {children}
        <FiltersTrigger
          open={open}
          count={activeFilterCount(filters)}
          controls={panelId}
          onToggle={() => {
            setOpen((value) => !value)
          }}
        />
      </div>
      <FiltersPanel id={panelId} open={open} filters={filters} onChange={onChange} />
    </div>
  )
}
