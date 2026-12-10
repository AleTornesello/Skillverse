import { Navigate, useParams, useSearchParams } from 'react-router'

import { useItems } from '../api/catalog'
import { BrowseHeader } from '../components/BrowseHeader'
import { ItemCard } from '../components/ItemCard'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import {
  categoryLabel,
  KIND_LABELS,
  kindFromPath,
  parseModelFamily,
  PATH_BY_KIND,
} from '../lib/catalog'

const PAGE_SIZE = 24
/** Items of one repository before others get a turn, so a large repository can't fill a page. */
const PER_REPO = 2

/** Third step of browsing: pick an agent or skill within a category. */
export function CategoryItemsPage() {
  const { kind: kindParam, category = '' } = useParams()
  const kind = kindFromPath(kindParam)
  const [searchParams, setSearchParams] = useSearchParams()
  const modelFamily = parseModelFamily(searchParams.get('model'))
  const page = Math.max(1, Number(searchParams.get('page')) || 1)
  const items = useItems({
    kind: kind ?? 'skill',
    category,
    modelFamily,
    page,
    pageSize: PAGE_SIZE,
    perRepo: PER_REPO,
  })

  if (kind === undefined) return <Navigate to="/" replace />
  const labels = KIND_LABELS[kind]
  const title = categoryLabel(category)
  const kindUrl = PATH_BY_KIND[kind] + (modelFamily ? `?model=${modelFamily}` : '')

  const update = (next: { model?: string; page?: number }) => {
    const params: Record<string, string> = {}
    const model = 'model' in next ? next.model : modelFamily
    if (model) params.model = model
    if (next.page && next.page > 1) params.page = String(next.page)
    setSearchParams(params)
  }

  return (
    <main className="page">
      <BrowseHeader
        crumbs={[
          { label: 'Home', to: '/' },
          { label: labels.plural, to: `/${kindUrl}` },
          { label: title },
        ]}
        title={`${title} ${labels.plural.toLowerCase()}`}
        modelFamily={modelFamily}
        onModelFamilyChange={(value) => {
          update({ model: value })
        }}
      />
      <QueryState
        isPending={items.isPending}
        error={items.error}
        isEmpty={items.data?.items.length === 0}
        loadingLabel={`Loading ${labels.plural.toLowerCase()}…`}
        emptyLabel={`No ${labels.plural.toLowerCase()} in this category.`}
      >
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
            onChange={(next) => {
              update({ page: next })
            }}
          />
        )}
      </QueryState>
    </main>
  )
}
