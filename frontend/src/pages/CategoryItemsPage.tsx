import { Navigate, useParams } from 'react-router'

import { useCategories, useItems } from '../api/catalog'
import { BrowseHeader } from '../components/BrowseHeader'
import { CardGridSkeleton } from '../components/CardGridSkeleton'
import { ItemCard } from '../components/ItemCard'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import { BrowseToolbar } from '../features/browse/BrowseToolbar'
import { SortSelect } from '../features/browse/SortSelect'
import { SubcategoryFilter } from '../features/browse/SubcategoryFilter'
import { useBrowseFilters } from '../features/browse/useBrowseFilters'
import { categoryLabel, KIND_LABELS, kindFromPath, PATH_BY_KIND } from '../lib/catalog'
import { effectiveSort, filtersQuery, hasCriteria, toQueryFilters } from '../lib/filters'
import { categoryMeta } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

const PAGE_SIZE = 24

/** Third step of browsing: pick an agent or skill within a category. */
export function CategoryItemsPage() {
  const { kind: kindParam, category = '' } = useParams()
  const kind = kindFromPath(kindParam)
  const { filters, page, update, setPage, clearAll } = useBrowseFilters()
  const sort = effectiveSort(filters)
  const queryFilters = toQueryFilters(filters)
  const categories = useCategories(kind ?? 'skill', queryFilters)
  const items = useItems({
    kind: kind ?? 'skill',
    category,
    subcategory: filters.sub,
    ...queryFilters,
    sort,
    page,
    pageSize: PAGE_SIZE,
    perRepo: filters.perRepo,
  })

  // The count is only meaningful for the whole category, not for a filtered list.
  const total = hasCriteria(filters) || filters.sub ? undefined : items.data?.total
  usePageMeta(categoryMeta(kind ?? 'skill', category, total))

  if (kind === undefined) return <Navigate to="/" replace />
  const labels = KIND_LABELS[kind]
  const plural = labels.plural.toLowerCase()
  const title = categoryLabel(category)

  return (
    <main className="page">
      <BrowseHeader
        crumbs={[
          { label: 'Home', to: '/' },
          {
            label: labels.plural,
            to: `/${PATH_BY_KIND[kind]}${filtersQuery({ ...filters, sub: undefined })}`,
          },
          { label: title },
        ]}
        title={`${title} ${plural}`}
      />
      <BrowseToolbar
        searchLabel={`Search ${title} ${plural}`}
        searchPlaceholder={`Search ${title} ${plural}`}
        filters={filters}
        onChange={update}
      >
        <SortSelect
          filters={filters}
          onChange={(next) => {
            update({ sort: next })
          }}
        />
      </BrowseToolbar>
      <SubcategoryFilter
        category={categories.data?.items.find(({ slug }) => slug === category)}
        filters={filters}
      />
      <QueryState
        isPending={items.isPending}
        error={items.error}
        isEmpty={items.data?.items.length === 0}
        loadingLabel={`Loading ${plural}…`}
        skeleton={<CardGridSkeleton label={`Loading ${plural}…`} count={9} />}
        emptyLabel={
          hasCriteria(filters) ? (
            <>
              No {plural} in this category match your search.{' '}
              <button type="button" className="link-button" onClick={clearAll}>
                Clear search and filters
              </button>
            </>
          ) : (
            `No ${plural} in this category.`
          )
        }
      >
        {items.data && (
          <p className="browse-count" aria-live="polite">
            {items.data.total} {items.data.total === 1 ? labels.singular.toLowerCase() : plural}
          </p>
        )}
        <ul className="card-grid">
          {items.data?.items.map((item) => (
            <li key={item.id}>
              <ItemCard item={item} />
            </li>
          ))}
        </ul>
        {items.data && (
          <Pagination
            page={items.data.page}
            pageSize={items.data.page_size}
            total={items.data.total}
            onChange={setPage}
          />
        )}
      </QueryState>
    </main>
  )
}
