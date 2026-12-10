import { Link, Navigate, useParams, useSearchParams } from 'react-router'

import { useCategories } from '../api/catalog'
import { BrowseHeader } from '../components/BrowseHeader'
import { CategoryIcon } from '../components/CategoryIcon'
import { QueryState } from '../components/QueryState'
import { KIND_LABELS, kindFromPath, parseModelFamily, PATH_BY_KIND } from '../lib/catalog'

/** Second step of browsing: pick a category of agents or skills. */
export function CategoriesPage() {
  const { kind: kindParam } = useParams()
  const kind = kindFromPath(kindParam)
  const [searchParams, setSearchParams] = useSearchParams()
  const modelFamily = parseModelFamily(searchParams.get('model'))
  const categories = useCategories(kind ?? 'skill', modelFamily)

  if (kind === undefined) return <Navigate to="/" replace />
  const labels = KIND_LABELS[kind]
  const modelQuery = modelFamily ? `?model=${modelFamily}` : ''

  return (
    <main className="page">
      <BrowseHeader
        crumbs={[{ label: 'Home', to: '/' }, { label: labels.plural }]}
        title={`${labels.plural} by category`}
        modelFamily={modelFamily}
        onModelFamilyChange={(value) => {
          setSearchParams(value ? { model: value } : {})
        }}
      />
      <QueryState
        isPending={categories.isPending}
        error={categories.error}
        isEmpty={categories.data?.items.length === 0}
        loadingLabel="Loading categories…"
        emptyLabel={`No ${labels.plural.toLowerCase()} have been indexed yet.`}
      >
        <ul className="category-grid">
          {categories.data?.items.map((category) => (
            <li key={category.slug}>
              <Link
                className="category-tile surface surface--interactive"
                to={`/${PATH_BY_KIND[kind]}/categories/${encodeURIComponent(category.slug)}${modelQuery}`}
              >
                <CategoryIcon slug={category.slug} />
                <span className="category-tile__text">
                  <span className="category-tile__name">{category.name}</span>
                  <span className="category-tile__count">
                    {category.count} {category.count === 1 ? labels.singular : labels.plural}
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </QueryState>
    </main>
  )
}
