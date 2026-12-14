import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo } from 'react'

import { useCurrentUser } from './auth'
import type { ItemKind } from './catalog'
import { apiDelete, apiGet, apiPut } from './client'
import type { components } from './schema'

type Schemas = components['schemas']

export type FavoriteKey = Schemas['FavoriteKey']
export type FavoriteKeysRead = Schemas['FavoriteKeysRead']
export type FavoriteRead = Schemas['FavoriteRead']
export type FavoritePage = Schemas['Page_FavoriteRead_']

const FAVORITES_KEY = ['favorites'] as const
const FAVORITE_IDS_KEY = [...FAVORITES_KEY, 'ids'] as const

function favoritePath(kind: ItemKind, id: string) {
  return `/api/v1/favorites/${kind}/${encodeURIComponent(id)}`
}

/** `kind:id`, to look a favorite up in a set. */
export function favoriteKey(kind: ItemKind, id: string) {
  return `${kind}:${id}`
}

/**
 * Which items the signed-in user saved, as a set of `favoriteKey`s. Empty for anonymous
 * visitors, without asking the API.
 */
export function useFavoriteIds() {
  const { data: user } = useCurrentUser()
  const query = useQuery({
    queryKey: FAVORITE_IDS_KEY,
    queryFn: ({ signal }) => apiGet<FavoriteKeysRead>('/api/v1/favorites/ids', signal),
    enabled: Boolean(user),
    staleTime: 5 * 60_000,
  })
  const ids = useMemo(
    () => new Set((query.data?.items ?? []).map((key) => favoriteKey(key.kind, key.item_id))),
    [query.data],
  )
  return { ids, isSignedIn: Boolean(user) }
}

/** The signed-in user's favorites with their items, newest first. */
export function useFavorites({
  kind,
  page,
  pageSize,
}: {
  kind?: ItemKind
  page: number
  pageSize: number
}) {
  return useQuery({
    queryKey: [...FAVORITES_KEY, 'list', { kind, page, pageSize }],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
      if (kind) params.set('kind', kind)
      return apiGet<FavoritePage>(`/api/v1/favorites?${params.toString()}`, signal)
    },
    placeholderData: keepPreviousData,
  })
}

function isFavoritesFilter(filters: unknown): boolean {
  return (
    typeof filters === 'object' &&
    filters !== null &&
    'favorites' in filters &&
    Boolean(filters.favorites)
  )
}

interface ToggleFavorite {
  kind: ItemKind
  id: string
  /** `true` saves the item, `false` removes it. */
  favorite: boolean
}

/**
 * Saves or removes a favorite. The mark updates at once and is rolled back if the API refuses;
 * lists narrowed to favorites and the account page's list are refreshed afterwards.
 */
export function useToggleFavorite() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ kind, id, favorite }: ToggleFavorite) =>
      favorite ? apiPut(favoritePath(kind, id)) : apiDelete(favoritePath(kind, id)),
    onMutate: async ({ kind, id, favorite }) => {
      await queryClient.cancelQueries({ queryKey: FAVORITE_IDS_KEY })
      const previous = queryClient.getQueryData<FavoriteKeysRead>(FAVORITE_IDS_KEY)
      const others = (previous?.items ?? []).filter(
        (key) => key.kind !== kind || key.item_id !== id,
      )
      queryClient.setQueryData<FavoriteKeysRead>(FAVORITE_IDS_KEY, {
        items: favorite ? [{ kind, item_id: id }, ...others] : others,
      })
      return { previous }
    },
    onError: (_error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(FAVORITE_IDS_KEY, context.previous)
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: FAVORITES_KEY }),
        queryClient.invalidateQueries({
          predicate: ({ queryKey }) =>
            (queryKey[0] === 'items' || queryKey[0] === 'categories') &&
            isFavoritesFilter(queryKey[2]),
        }),
      ]),
  })
}
