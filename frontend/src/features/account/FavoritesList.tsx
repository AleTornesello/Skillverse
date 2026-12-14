import { useId, useState } from 'react'

import type { ItemKind } from '../../api/catalog'
import { useFavorites } from '../../api/favorites'
import { CardGridSkeleton } from '../../components/CardGridSkeleton'
import { ItemCard } from '../../components/ItemCard'
import { Pagination } from '../../components/Pagination'
import { QueryState } from '../../components/QueryState'
import { KIND_LABELS } from '../../lib/catalog'

const PAGE_SIZE = 12
const KINDS = Object.keys(KIND_LABELS) as ItemKind[]

/** The signed-in user's favorite skills, agents and workflows, newest first. */
export function FavoritesList() {
  const id = useId()
  const [kind, setKind] = useState<ItemKind | undefined>(undefined)
  const [page, setPage] = useState(1)
  const favorites = useFavorites({ kind, page, pageSize: PAGE_SIZE })
  // Removing the last favorite of a page leaves it empty: show the new last page instead.
  const lastPage = Math.max(1, Math.ceil((favorites.data?.total ?? 0) / PAGE_SIZE))
  if (favorites.data && !favorites.isPlaceholderData && page > lastPage) setPage(lastPage)
  const what = kind ? KIND_LABELS[kind].plural.toLowerCase() : 'favorites'

  return (
    <section className="account-section surface" aria-labelledby={id}>
      <div className="account-section__header">
        <h2 id={id} className="account-section__title">
          Favorites
        </h2>
        <div className="field">
          <label htmlFor={`${id}-kind`}>Show</label>
          <select
            id={`${id}-kind`}
            className="select"
            value={kind ?? ''}
            onChange={(event) => {
              setKind(KINDS.find((value) => value === event.target.value))
              setPage(1)
            }}
          >
            <option value="">Everything</option>
            {KINDS.map((value) => (
              <option key={value} value={value}>
                {KIND_LABELS[value].plural}
              </option>
            ))}
          </select>
        </div>
      </div>
      <QueryState
        isPending={favorites.isPending}
        error={favorites.error}
        isEmpty={favorites.data?.items.length === 0}
        skeleton={<CardGridSkeleton label="Loading favorites…" count={2} />}
        emptyLabel={
          kind
            ? `No favorite ${what} yet.`
            : 'No favorites yet. Use the heart on a skill, agent or workflow to save it here.'
        }
      >
        <ul className="card-grid">
          {favorites.data?.items.map((favorite) => (
            <li key={`${favorite.kind}:${favorite.item.id}`}>
              <ItemCard item={favorite.item} />
            </li>
          ))}
        </ul>
        {favorites.data && (
          <Pagination
            page={favorites.data.page}
            pageSize={favorites.data.page_size}
            total={favorites.data.total}
            onChange={setPage}
          />
        )}
      </QueryState>
    </section>
  )
}
