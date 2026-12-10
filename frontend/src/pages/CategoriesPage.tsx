import { Link, Navigate, useParams, useSearchParams } from 'react-router'

import { useCategories } from '../api/catalog'
import { ModelFamilyFilter } from '../components/ModelFamilyFilter'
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
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <Link to="/">Home</Link> / <span aria-current="page">{labels.plural}</span>
      </nav>
      <div className="page__header">
        <h1>{labels.plural} by category</h1>
        <ModelFamilyFilter
          value={modelFamily}
          onChange={(value) => {
            setSearchParams(value ? { model: value } : {})
          }}
        />
      </div>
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
                className="category-tile"
                to={`/${PATH_BY_KIND[kind]}/categories/${encodeURIComponent(category.slug)}${modelQuery}`}
              >
                <span className="category-tile__name">{category.name}</span>
                <span className="category-tile__count">
                  {category.count} {category.count === 1 ? labels.singular : labels.plural}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </QueryState>
    </main>
  )
}
