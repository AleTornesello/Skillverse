import { Link, Navigate, useParams } from 'react-router'

import { useCategories, useItems } from '../api/catalog'
import { BrowseHeader } from '../components/BrowseHeader'
import { CardGridSkeleton } from '../components/CardGridSkeleton'
import { CategoryGridSkeleton } from '../components/CategoryGridSkeleton'
import { CategoryIcon } from '../components/CategoryIcon'
import { ItemCard } from '../components/ItemCard'
import { QueryState } from '../components/QueryState'
import { BrowseToolbar } from '../features/browse/BrowseToolbar'
import { useBrowseFilters } from '../features/browse/useBrowseFilters'
import { KIND_LABELS, kindFromPath, PATH_BY_KIND } from '../lib/catalog'
import { filtersQuery, hasCriteria, toQueryFilters } from '../lib/filters'
import { kindMeta } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

/** Best matches shown above the categories while searching. */
const TOP_MATCHES = 6

/** Second step of browsing: pick a category of agents or skills, or search them all. */
export function CategoriesPage() {
  const { kind: kindParam } = useParams()
  const kind = kindFromPath(kindParam)
  const { filters, update, clearAll } = useBrowseFilters()
  const queryFilters = toQueryFilters(filters)
  const categories = useCategories(kind ?? 'skill', queryFilters)
  const searching = Boolean(filters.q)
  const matches = useItems({
    kind: kind ?? 'skill',
    ...queryFilters,
    sort: 'relevance',
    perRepo: filters.perRepo,
    page: 1,
    pageSize: TOP_MATCHES,
    enabled: searching,
  })

  usePageMeta(kindMeta(kind ?? 'skill'))

  if (kind === undefined) return <Navigate to="/" replace />
  const labels = KIND_LABELS[kind]
  const plural = labels.plural.toLowerCase()
  const linkQuery = filtersQuery(filters)
  const filtered = hasCriteria(filters)

  return (
    <main className="page">
      <BrowseHeader
        crumbs={[{ label: 'Home', to: '/' }, { label: labels.plural }]}
        title={`${labels.plural} by category`}
      />
      <BrowseToolbar
        searchLabel={`Search ${plural}`}
        searchPlaceholder={`Search all ${plural} by name, description or tag`}
        filters={filters}
        onChange={update}
      />
      {searching && (matches.isPending || (matches.data?.total ?? 0) > 0) && (
        <section className="browse-section" aria-labelledby="top-matches-title">
          <h2 id="top-matches-title" className="browse-section__title">
            Best matches
          </h2>
          <QueryState
            isPending={matches.isPending}
            error={matches.error}
            skeleton={<CardGridSkeleton label={`Searching ${plural}…`} count={3} />}
          >
            <ul className="card-grid">
              {matches.data?.items.map((item) => (
                <li key={item.id}>
                  <ItemCard item={item} />
                </li>
              ))}
            </ul>
          </QueryState>
        </section>
      )}
      <section className="browse-section" aria-labelledby="categories-title">
        <h2
          id="categories-title"
          className={filtered ? 'browse-section__title' : 'visually-hidden'}
        >
          {filtered ? 'Categories with matches' : 'Categories'}
        </h2>
        <QueryState
          isPending={categories.isPending}
          error={categories.error}
          isEmpty={categories.data?.items.length === 0}
          loadingLabel="Loading categories…"
          skeleton={<CategoryGridSkeleton label="Loading categories…" />}
          emptyLabel={
            filtered ? (
              <>
                No {plural} match your search.{' '}
                <button type="button" className="link-button" onClick={clearAll}>
                  Clear search and filters
                </button>
              </>
            ) : (
              `No ${plural} have been indexed yet.`
            )
          }
        >
          <ul className="category-grid">
            {categories.data?.items.map((category) => (
              <li key={category.slug}>
                <Link
                  className="category-tile surface surface--interactive"
                  to={`/${PATH_BY_KIND[kind]}/categories/${encodeURIComponent(category.slug)}${linkQuery}`}
                >
                  <CategoryIcon slug={category.slug} />
                  <span className="category-tile__text">
                    <span className="category-tile__name">{category.name}</span>
                    <span className="category-tile__count">
                      {category.count} {filtered && 'matching '}
                      {category.count === 1 ? labels.singular : labels.plural}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </QueryState>
      </section>
    </main>
  )
}
