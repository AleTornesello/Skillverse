import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

type Schemas = components['schemas']

export type ItemKind = Schemas['ItemKind']
export type ModelFamily = Schemas['ModelFamily']
export type Tool = Schemas['Tool']
export type CategoryRead = Schemas['CategoryRead']
export type SubcategoryRead = Schemas['SubcategoryRead']
export type CatalogItemSummary = Schemas['CatalogItemSummary']
export type CatalogItemRead = Schemas['CatalogItemRead']
export type ItemVariant = Schemas['ItemVariant']
export type WorkflowDetails = Schemas['WorkflowDetails']
export type RepositoryRead = Schemas['RepositoryRead']
export type CategoryPage = Schemas['Page_CategoryRead_']
export type ItemPage = Schemas['Page_CatalogItemSummary_']

/** Largest page the API serves; used where the UI shows a whole list at once. */
export const MAX_PAGE_SIZE = 100

const PLURAL: Record<ItemKind, 'skills' | 'agents' | 'workflows'> = {
  skill: 'skills',
  agent: 'agents',
  workflow: 'workflows',
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

function repoPath(fullName: string): string {
  const [owner = '', name = ''] = fullName.split('/')
  return `/api/v1/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`
}

/** Search and filters accepted by both the item lists and the category counts. */
export interface ItemQueryFilters {
  q?: string
  modelFamily?: ModelFamily
  /** GitHub owner (`acme`) or repository (`acme/tools`). */
  repository?: string
  /** ISO date-times bounding when the item's files last changed on GitHub. */
  updatedAfter?: string
  updatedBefore?: string
  /** Only items of repositories with at least this many GitHub stars. */
  minStars?: number
  /** Only the signed-in user's favorites. */
  favorites?: boolean
}

function filterParams(filters: ItemQueryFilters) {
  return {
    q: filters.q,
    model_family: filters.modelFamily,
    repository: filters.repository,
    updated_after: filters.updatedAfter,
    updated_before: filters.updatedBefore,
    min_stars: filters.minStars,
    favorites: filters.favorites ? 'true' : undefined,
  }
}

/** Categories holding items that match the filters, with how many match. */
export function useCategories(kind: ItemKind, filters: ItemQueryFilters = {}) {
  return useQuery({
    queryKey: ['categories', kind, filters],
    queryFn: ({ signal }) =>
      apiGet<CategoryPage>(
        `/api/v1/categories${query({ kind, ...filterParams(filters), page_size: MAX_PAGE_SIZE })}`,
        signal,
      ),
    placeholderData: keepPreviousData,
  })
}

export type ItemSort = Schemas['ItemListSort']

export interface ItemListParams extends ItemQueryFilters {
  kind: ItemKind
  category?: string
  /** Slug of a sub-category of `category`. */
  subcategory?: string
  sort?: ItemSort
  page: number
  pageSize: number
  /** Most items of one repository per round of results; omit for plain sort order. */
  perRepo?: number
  /** `false` skips the request, e.g. while there is nothing to search for. */
  enabled?: boolean
}

export function useItems({
  kind,
  category,
  subcategory,
  sort,
  page,
  pageSize,
  perRepo,
  enabled = true,
  ...filters
}: ItemListParams) {
  return useQuery({
    queryKey: ['items', kind, { category, subcategory, sort, page, pageSize, perRepo, ...filters }],
    queryFn: ({ signal }) =>
      apiGet<ItemPage>(
        `/api/v1/${PLURAL[kind]}${query({
          category,
          subcategory,
          ...filterParams(filters),
          sort,
          page,
          page_size: pageSize,
          per_repo: perRepo,
        })}`,
        signal,
      ),
    placeholderData: keepPreviousData,
    enabled,
  })
}

export function useItem(kind: ItemKind, id: string | undefined) {
  return useQuery({
    queryKey: ['item', kind, id],
    queryFn: ({ signal }) =>
      apiGet<CatalogItemRead>(`/api/v1/${PLURAL[kind]}/${encodeURIComponent(id ?? '')}`, signal),
    enabled: id !== undefined,
  })
}

export function useRepository(fullName: string) {
  return useQuery({
    queryKey: ['repository', fullName],
    queryFn: ({ signal }) => apiGet<RepositoryRead>(repoPath(fullName), signal),
  })
}

export function useRepositoryItems(fullName: string, kind: ItemKind) {
  return useQuery({
    queryKey: ['repository-items', fullName, kind],
    queryFn: ({ signal }) =>
      apiGet<ItemPage>(
        `${repoPath(fullName)}/${PLURAL[kind]}${query({ page_size: MAX_PAGE_SIZE })}`,
        signal,
      ),
  })
}
