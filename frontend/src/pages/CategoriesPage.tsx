import { Navigate, useParams } from 'react-router'

import { useCategories, useItems } from '../api/catalog'
import { BrowseHeader } from '../components/BrowseHeader'
import { CardGridSkeleton } from '../components/CardGridSkeleton'
import { CategoryCard } from '../components/CategoryCard'
import { CategoryGridSkeleton } from '../components/CategoryGridSkeleton'
import { CategoryTile } from '../components/CategoryTile'
import { ItemCard } from '../components/ItemCard'
import { QueryState } from '../components/QueryState'
import { BrowseToolbar } from '../features/browse/BrowseToolbar'
import { useBrowseFilters } from '../features/browse/useBrowseFilters'
import { KIND_LABELS, kindFromPath, PATH_BY_KIND, splitCategories } from '../lib/catalog'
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
  const filtered = hasCriteria(filters)
  const { divided, whole } = splitCategories(categories.data?.items ?? [])

  const categoryPath = (category: string, sub?: string) =>
    `/${PATH_BY_KIND[kind]}/categories/${encodeURIComponent(category)}${filtersQuery({ ...filters, sub })}`
  const countLabel = (count: number) =>
    `${String(count)} ${filtered ? 'matching ' : ''}${count === 1 ? labels.singular.toLowerCase() : plural}`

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
          {divided.length > 0 && (
            <ul className="category-grid">
              {divided.map((category) => (
                <li key={category.slug}>
                  <CategoryCard
                    category={category}
                    count={countLabel(category.count)}
                    linkTo={(subcategory) => categoryPath(category.slug, subcategory)}
                  />
                </li>
              ))}
            </ul>
          )}
          {divided.length > 0 && whole.length > 0 && (
            <h3 className="category-tiles__title">More categories</h3>
          )}
          {whole.length > 0 && (
            <ul className="category-tiles">
              {whole.map((category) => (
                <li key={category.slug}>
                  <CategoryTile
                    category={category}
                    count={countLabel(category.count)}
                    to={categoryPath(category.slug)}
                  />
                </li>
              ))}
            </ul>
          )}
        </QueryState>
      </section>
    </main>
  )
}
