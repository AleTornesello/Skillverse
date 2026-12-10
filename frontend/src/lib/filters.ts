import type { ItemQueryFilters, ModelFamily } from '../api/catalog'
import { STALE_AFTER_MONTHS } from './activity'
import { parseModelFamily } from './catalog'

/** "Last updated" choices, as kept in the URL (`?updated=`). */
export const UPDATED_OPTIONS = {
  month: 'In the past month',
  quarter: 'In the past 3 months',
  current: `In the past ${String(STALE_AFTER_MONTHS)} months (not outdated)`,
  year: 'In the past year',
  outdated: `Outdated (over ${String(STALE_AFTER_MONTHS)} months ago)`,
} as const

export type UpdatedOption = keyof typeof UPDATED_OPTIONS

export const SORT_OPTIONS = {
  relevance: 'Best match',
  name: 'Name',
  updated: 'Recently updated',
} as const

export type SortOption = keyof typeof SORT_OPTIONS

/** What the user searched and filtered by: the state behind the browsing pages' URL. */
export interface BrowseFilters {
  q?: string
  model?: ModelFamily
  /** GitHub owner (`acme`) or repository (`acme/tools`). */
  repo?: string
  updated?: UpdatedOption
  /** Omitted for the default order: best match while searching, otherwise name. */
  sort?: SortOption
}

function pick<T extends string>(options: Record<T, string>, value: string | null): T | undefined {
  return Object.keys(options).find((key): key is T => key === value)
}

/** Owner or `owner/name`, as GitHub allows them; anything else is ignored. */
const REPOSITORY_PATTERN = /^[\w.-]+(\/[\w.-]+)?$/

export function isValidRepository(value: string) {
  return REPOSITORY_PATTERN.test(value)
}

export function parseFilters(params: URLSearchParams): BrowseFilters {
  const q = params.get('q')?.trim()
  const repo = params.get('repo')?.trim()
  return {
    q: q || undefined,
    model: parseModelFamily(params.get('model')),
    repo: repo && isValidRepository(repo) ? repo : undefined,
    updated: pick(UPDATED_OPTIONS, params.get('updated')),
    sort: pick(SORT_OPTIONS, params.get('sort')),
  }
}

/** URL query for the filters (and a page past the first), without empty values. */
export function filtersToParams(filters: BrowseFilters, page = 1): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.q) params.set('q', filters.q)
  if (filters.model) params.set('model', filters.model)
  if (filters.repo) params.set('repo', filters.repo)
  if (filters.updated) params.set('updated', filters.updated)
  if (filters.sort) params.set('sort', filters.sort)
  if (page > 1) params.set('page', String(page))
  return params
}

/** `?…` suffix for a link that keeps the filters, or `''` when there are none. */
export function filtersQuery(filters: BrowseFilters): string {
  const text = filtersToParams(filters).toString()
  return text ? `?${text}` : ''
}

/** How many advanced filters are set (the search text and the sort order don't count). */
export function activeFilterCount(filters: BrowseFilters): number {
  return [filters.model, filters.repo, filters.updated].filter(Boolean).length
}

export function hasCriteria(filters: BrowseFilters): boolean {
  return Boolean(filters.q) || activeFilterCount(filters) > 0
}

/** The sort the list is shown in: the chosen one, else best match while searching, else name. */
export function effectiveSort(filters: BrowseFilters): SortOption {
  if (filters.sort === 'relevance' && !filters.q) return 'name'
  return filters.sort ?? (filters.q ? 'relevance' : 'name')
}

function monthsBefore(date: Date, months: number) {
  const result = new Date(date)
  result.setUTCMonth(result.getUTCMonth() - months)
  return result.toISOString()
}

/** `updated_after` / `updated_before` bounds for a "last updated" choice. Bounds are taken from
 * the start of the current UTC day, so the query (and its cache key) only changes once a day. */
export function updatedRange(
  option: UpdatedOption | undefined,
  now: Date = new Date(),
): { updatedAfter?: string; updatedBefore?: string } {
  if (option === undefined) return {}
  const today = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()))
  switch (option) {
    case 'month':
      return { updatedAfter: monthsBefore(today, 1) }
    case 'quarter':
      return { updatedAfter: monthsBefore(today, 3) }
    case 'current':
      return { updatedAfter: monthsBefore(today, STALE_AFTER_MONTHS) }
    case 'year':
      return { updatedAfter: monthsBefore(today, 12) }
    case 'outdated':
      return { updatedBefore: monthsBefore(today, STALE_AFTER_MONTHS) }
  }
}

/** The API's search and filter parameters for the filters in the URL. */
export function toQueryFilters(filters: BrowseFilters, now: Date = new Date()): ItemQueryFilters {
  return {
    q: filters.q,
    modelFamily: filters.model,
    repository: filters.repo,
    ...updatedRange(filters.updated, now),
  }
}
