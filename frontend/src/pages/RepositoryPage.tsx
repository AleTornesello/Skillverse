import { useId, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'

import {
  MAX_PAGE_SIZE,
  useItem,
  useRepository,
  useRepositoryItems,
  type ItemKind,
  type RepositoryRead,
} from '../api/catalog'
import { Breadcrumb, type Crumb } from '../components/Breadcrumb'
import { LanguageChip } from '../components/LanguageChip'
import { QueryState } from '../components/QueryState'
import { categoryLabel, KIND_LABELS, PATH_BY_KIND } from '../lib/catalog'
import { repositoryMeta } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'
import { ItemDetail } from '../features/repository/ItemDetail'
import { RepositoryItemsNav } from '../features/repository/RepositoryItemsNav'
import { RepositoryItemsToggle } from '../features/repository/RepositoryItemsToggle'
import {
  RepositoryItemsSkeleton,
  RepositoryPageSkeleton,
} from '../features/repository/RepositoryPageSkeleton'

const KINDS: ItemKind[] = ['agent', 'skill', 'workflow']

interface SelectedItem {
  name: string
  category: string
}

/** Home / Kind / Category / Project / Item, falling back to the project while no item is known. */
function detailCrumbs(fullName: string, kind: ItemKind, item: SelectedItem | undefined): Crumb[] {
  const kindPath = `/${PATH_BY_KIND[kind]}`
  const home: Crumb = { label: 'Home', to: '/' }
  const kindCrumb: Crumb = { label: KIND_LABELS[kind].plural, to: kindPath }
  if (!item) return [home, kindCrumb, { label: fullName }]
  return [
    home,
    kindCrumb,
    {
      label: categoryLabel(item.category),
      to: `${kindPath}/categories/${encodeURIComponent(item.category)}`,
    },
    { label: fullName, to: `?kind=${kind}` },
    { label: item.name },
  ]
}

function countOf(repository: RepositoryRead, kind: ItemKind): number {
  const counts: Record<ItemKind, number> = {
    agent: repository.agents_count,
    skill: repository.skills_count,
    workflow: repository.workflows_count,
  }
  return counts[kind]
}

/** Detail page of a project: one item's full text, and the project's other items by category. */
export function RepositoryPage() {
  const { owner = '', name = '' } = useParams()
  const fullName = `${owner}/${name}`
  const [searchParams] = useSearchParams()
  const repository = useRepository(fullName)

  const kindParam = searchParams.get('kind')
  const requestedKind = KINDS.find((kind) => kind === kindParam)
  // The first kind the project has any of, agents while the project is loading.
  const data = repository.data
  const fallbackKind: ItemKind = (data && KINDS.find((k) => countOf(data, k) > 0)) ?? 'agent'
  const kind = requestedKind ?? fallbackKind
  const items = useRepositoryItems(fullName, kind)
  const selectedId = searchParams.get('item') ?? items.data?.items[0]?.id
  // Shares its cache with ItemDetail; the side list gives the name and category sooner.
  const selectedDetail = useItem(kind, selectedId)
  const selectedItem =
    items.data?.items.find((item) => item.id === selectedId) ?? selectedDetail.data
  // Narrow screens stack the list above the item, so it starts collapsed to keep the item in view.
  const [listOpen, setListOpen] = useState(false)
  const listId = useId()
  usePageMeta(
    repository.data
      ? // Like the link preview, only a link to one item is about that item.
        repositoryMeta(repository.data, searchParams.has('item') ? selectedItem : undefined)
      : {
          title: fullName,
          description: `AI agents, skills and agentic workflows from ${fullName}, on Skillverse.`,
          path: `/repositories/${fullName}`,
        },
  )

  return (
    <main className="page">
      <Breadcrumb crumbs={detailCrumbs(fullName, kind, selectedItem)} />
      <QueryState
        isPending={repository.isPending}
        error={repository.error}
        loadingLabel="Loading project…"
        skeleton={<RepositoryPageSkeleton label="Loading project…" />}
      >
        {repository.data && (
          <>
            <header className="repo-header">
              <h1>{repository.data.full_name}</h1>
              {repository.data.description && <p>{repository.data.description}</p>}
              <p className="repo-header__meta">
                <span className="badge badge--stars">★ {repository.data.stars}</span>
                {repository.data.language && <LanguageChip language={repository.data.language} />}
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
                  {KIND_LABELS[tabKind].short} ({countOf(repository.data, tabKind)})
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
                  <RepositoryItemsToggle
                    open={listOpen}
                    label={`${KIND_LABELS[kind].plural} in this project (${String(items.data?.total ?? 0)})`}
                    controls={listId}
                    onToggle={() => {
                      setListOpen((open) => !open)
                    }}
                  />
                  <div
                    id={listId}
                    className={listOpen ? 'repo-list' : 'repo-list repo-list--collapsed'}
                  >
                    <RepositoryItemsNav
                      items={items.data?.items ?? []}
                      selectedId={selectedId}
                      label={`${KIND_LABELS[kind].plural} in this project`}
                      onSelect={() => {
                        setListOpen(false)
                      }}
                    />
                    {items.data && items.data.total > MAX_PAGE_SIZE && (
                      <p className="state state--inline">
                        Showing the first {MAX_PAGE_SIZE} of {items.data.total}.
                      </p>
                    )}
                  </div>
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
