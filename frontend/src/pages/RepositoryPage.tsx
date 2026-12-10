import { Link, useParams, useSearchParams } from 'react-router'

import {
  MAX_PAGE_SIZE,
  useRepository,
  useRepositoryItems,
  type ItemKind,
  type RepositoryRead,
} from '../api/catalog'
import { Breadcrumb } from '../components/Breadcrumb'
import { QueryState } from '../components/QueryState'
import { KIND_LABELS } from '../lib/catalog'
import { ItemDetail } from '../features/repository/ItemDetail'
import { RepositoryItemsNav } from '../features/repository/RepositoryItemsNav'
import {
  RepositoryItemsSkeleton,
  RepositoryPageSkeleton,
} from '../features/repository/RepositoryPageSkeleton'

const KINDS: ItemKind[] = ['agent', 'skill']

function countOf(repository: RepositoryRead, kind: ItemKind): number {
  return kind === 'agent' ? repository.agents_count : repository.skills_count
}

/** Detail page of a project: one item's full text, and the project's other items by category. */
export function RepositoryPage() {
  const { owner = '', name = '' } = useParams()
  const fullName = `${owner}/${name}`
  const [searchParams] = useSearchParams()
  const repository = useRepository(fullName)

  const kindParam = searchParams.get('kind')
  const requestedKind = KINDS.find((kind) => kind === kindParam)
  const fallbackKind: ItemKind = repository.data?.agents_count === 0 ? 'skill' : 'agent'
  const kind = requestedKind ?? fallbackKind
  const items = useRepositoryItems(fullName, kind)
  const selectedId = searchParams.get('item') ?? items.data?.items[0]?.id

  return (
    <main className="page">
      <Breadcrumb crumbs={[{ label: 'Home', to: '/' }, { label: fullName }]} />
      <QueryState
        isPending={repository.isPending}
        error={repository.error}
        loadingLabel="Loading project…"
        skeleton={<RepositoryPageSkeleton label="Loading project…" />}
      >
        {repository.data && (
          <>
            <header className="repo-header">
              <p className="eyebrow">Project</p>
              <h1>{repository.data.full_name}</h1>
              {repository.data.description && <p>{repository.data.description}</p>}
              <p className="repo-header__meta">
                <span className="badge">★ {repository.data.stars}</span>
                {repository.data.language && (
                  <span className="badge">{repository.data.language}</span>
                )}
                <a
                  className="btn"
                  href={repository.data.html_url}
                  target="_blank"
                  rel="noreferrer noopener"
                >
                  View on GitHub
                </a>
              </p>
            </header>
            <nav className="tabs" aria-label="Item type">
              {KINDS.map((tabKind) => (
                <Link
                  key={tabKind}
                  to={`?kind=${tabKind}`}
                  replace
                  className="tabs__tab"
                  aria-current={tabKind === kind ? 'page' : undefined}
                >
                  {KIND_LABELS[tabKind].plural} ({countOf(repository.data, tabKind)})
                </Link>
              ))}
            </nav>
            <QueryState
              isPending={items.isPending}
              error={items.error}
              skeleton={
                <output className="skeleton-region">
                  <RepositoryItemsSkeleton
                    label={`Loading ${KIND_LABELS[kind].plural.toLowerCase()}…`}
                  />
                </output>
              }
              isEmpty={items.data?.items.length === 0}
              emptyLabel={`This project has no ${KIND_LABELS[kind].plural.toLowerCase()}.`}
            >
              <div className="repo-layout">
                <aside>
                  <RepositoryItemsNav
                    items={items.data?.items ?? []}
                    selectedId={selectedId}
                    label={`${KIND_LABELS[kind].plural} in this project`}
                  />
                  {items.data && items.data.total > MAX_PAGE_SIZE && (
                    <p className="state state--inline">
                      Showing the first {MAX_PAGE_SIZE} of {items.data.total}.
                    </p>
                  )}
                </aside>
                <div>{selectedId && <ItemDetail kind={kind} id={selectedId} />}</div>
              </div>
            </QueryState>
          </>
        )}
      </QueryState>
    </main>
  )
}
