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
  stars_desc: 'Most popular',
  stars_asc: 'Least popular',
  updated: 'Recently updated',
  name: 'Name',
} as const

export type SortOption = keyof typeof SORT_OPTIONS

/** Minimum star counts offered by the stars filter. */
export const STAR_OPTIONS = [10, 50, 100, 500, 1000, 5000, 10000] as const

/** Items per repository when the per-repository limit is first turned on. */
export const DEFAULT_PER_REPO = 3
/** Largest per-repository limit the API accepts. */
export const MAX_PER_REPO = 100

/** What the user searched and filtered by: the state behind the browsing pages' URL. */
export interface BrowseFilters {
  q?: string
  /** Slug of a sub-category; only used within a category. */
  sub?: string
  model?: ModelFamily
  /** GitHub owner (`acme`) or repository (`acme/tools`). */
  repo?: string
  updated?: UpdatedOption
  /** Only items of repositories with at least this many GitHub stars. */
  stars?: number
  /** When set, at most this many items of one repository before others get a turn. */
  perRepo?: number
  /** Omitted for the default order: best match while searching, otherwise most popular. */
  sort?: SortOption
  /** Only the signed-in user's favorites. */
  favorites?: boolean
}

function pick<T extends string>(options: Record<T, string>, value: string | null): T | undefined {
  return Object.keys(options).find((key): key is T => key === value)
}

/** Owner or `owner/name`, as GitHub allows them; anything else is ignored. */
const REPOSITORY_PATTERN = /^[\w.-]+(\/[\w.-]+)?$/

export function isValidRepository(value: string) {
  return REPOSITORY_PATTERN.test(value)
}

/** Slug of a sub-category, as the API names them. */
const SLUG_PATTERN = /^[a-z0-9-]{1,100}$/

/** A whole number from `min` to `max`, or `undefined`. */
export function parseCount(value: string | null, min: number, max = Number.MAX_SAFE_INTEGER) {
  // Stryker disable next-line ConditionalExpression: the pattern rejects null too ("null"); the check is for the type
  if (value === null || !/^\d+$/.test(value)) return undefined
  const count = Number(value)
  return count >= min && count <= max ? count : undefined
}

export function parseFilters(params: URLSearchParams): BrowseFilters {
  const q = params.get('q')?.trim()
  const repo = params.get('repo')?.trim()
  const sub = params.get('sub')
  return {
    q: q || undefined,
    sub: sub && SLUG_PATTERN.test(sub) ? sub : undefined,
    model: parseModelFamily(params.get('model')),
    repo: repo && isValidRepository(repo) ? repo : undefined,
    updated: pick(UPDATED_OPTIONS, params.get('updated')),
    stars: parseCount(params.get('stars'), 1),
    perRepo: parseCount(params.get('per_repo'), 1, MAX_PER_REPO),
    sort: pick(SORT_OPTIONS, params.get('sort')),
    favorites: params.get('favorites') === '1' || undefined,
  }
}

/** URL query for the filters (and a page past the first), without empty values. */
export function filtersToParams(filters: BrowseFilters, page = 1): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.q) params.set('q', filters.q)
  if (filters.sub) params.set('sub', filters.sub)
  if (filters.model) params.set('model', filters.model)
  if (filters.repo) params.set('repo', filters.repo)
  if (filters.updated) params.set('updated', filters.updated)
  if (filters.stars) params.set('stars', String(filters.stars))
  if (filters.perRepo) params.set('per_repo', String(filters.perRepo))
  if (filters.sort) params.set('sort', filters.sort)
  if (filters.favorites) params.set('favorites', '1')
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
  return [
    filters.favorites,
    filters.model,
    filters.repo,
    filters.updated,
    filters.stars,
    filters.perRepo,
  ].filter(Boolean).length
}

export function hasCriteria(filters: BrowseFilters): boolean {
  return Boolean(filters.q) || activeFilterCount(filters) > 0
}

/** The sort the list is shown in: the chosen one, else the default (see `defaultSort`). */
export function effectiveSort(filters: BrowseFilters): SortOption {
  if (filters.sort === undefined || (filters.sort === 'relevance' && !filters.q)) {
    return defaultSort(filters)
  }
  return filters.sort
}

/** The order used when none is chosen: best match while searching, otherwise most popular. */
export function defaultSort(filters: BrowseFilters): SortOption {
  return filters.q ? 'relevance' : 'stars_desc'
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
    minStars: filters.stars,
    favorites: filters.favorites,
    ...updatedRange(filters.updated, now),
  }
}
