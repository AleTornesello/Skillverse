import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

type Schemas = components['schemas']

export type ItemKind = Schemas['ItemKind']
export type ModelFamily = Schemas['ModelFamily']
export type Tool = Schemas['Tool']
export type CategoryRead = Schemas['CategoryRead']
export type CatalogItemSummary = Schemas['CatalogItemSummary']
export type CatalogItemRead = Schemas['CatalogItemRead']
export type ItemVariant = Schemas['ItemVariant']
export type RepositoryRead = Schemas['RepositoryRead']
export type CategoryPage = Schemas['Page_CategoryRead_']
export type ItemPage = Schemas['Page_CatalogItemSummary_']

/** Largest page the API serves; used where the UI shows a whole list at once. */
export const MAX_PAGE_SIZE = 100

const PLURAL: Record<ItemKind, 'skills' | 'agents'> = { skill: 'skills', agent: 'agents' }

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

export function useCategories(kind: ItemKind, modelFamily?: ModelFamily) {
  return useQuery({
    queryKey: ['categories', kind, modelFamily],
    queryFn: ({ signal }) =>
      apiGet<CategoryPage>(
        `/api/v1/categories${query({ kind, model_family: modelFamily, page_size: MAX_PAGE_SIZE })}`,
        signal,
      ),
  })
}

export interface ItemListParams {
  kind: ItemKind
  category?: string
  modelFamily?: ModelFamily
  page: number
  pageSize: number
  /** Most items of one repository per round of results; omit for plain sort order. */
  perRepo?: number
}

export function useItems({ kind, category, modelFamily, page, pageSize, perRepo }: ItemListParams) {
  return useQuery({
    queryKey: ['items', kind, { category, modelFamily, page, pageSize, perRepo }],
    queryFn: ({ signal }) =>
      apiGet<ItemPage>(
        `/api/v1/${PLURAL[kind]}${query({
          category,
          model_family: modelFamily,
          page,
          page_size: pageSize,
          per_repo: perRepo,
        })}`,
        signal,
      ),
    placeholderData: keepPreviousData,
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
