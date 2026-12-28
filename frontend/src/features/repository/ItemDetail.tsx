import { lazy, Suspense } from 'react'

import { useItem, type ItemKind } from '../../api/catalog'
import { FavoriteButton } from '../../components/FavoriteButton'
import { ModelBadges } from '../../components/ModelBadges'
import { QueryState } from '../../components/QueryState'
import { StaleNotice } from '../../components/StaleNotice'
import { ReportButton } from '../itemReports/ReportButton'
import { InstallPanel } from './InstallPanel'
import { ItemDetailSkeleton, MarkdownSkeletonLines } from './ItemDetailSkeleton'
import { WorkflowDetailsList } from './WorkflowDetailsList'
import { formatActivityDate } from '../../lib/activity'
import { categoryLabel, KIND_LABELS, TOOL_LABELS } from '../../lib/catalog'

// The Markdown renderer is large, so it is loaded only when a definition is shown.
const MarkdownContent = lazy(() =>
  import('../../components/MarkdownContent').then((m) => ({ default: m.MarkdownContent })),
)

/** The full text of one skill, agent or workflow, with its metadata. */
export function ItemDetail({ kind, id }: Readonly<{ kind: ItemKind; id: string }>) {
  const { data: item, isPending, error } = useItem(kind, id)
  const entries = Object.entries(item?.frontmatter ?? {})
  const variants = item?.variants ?? []
  const lastChangeAt = variants[0]?.last_commit_at ?? item?.last_activity_at

  return (
    <QueryState
      isPending={isPending}
      error={error}
      loadingLabel={`Loading ${KIND_LABELS[kind].singular.toLowerCase()}…`}
      skeleton={
        <ItemDetailSkeleton label={`Loading ${KIND_LABELS[kind].singular.toLowerCase()}…`} />
      }
    >
      {item && (
        <article className="item-detail surface" aria-labelledby="item-detail-title">
          <header className="item-detail__header">
            <p className="eyebrow">
              {KIND_LABELS[kind].singular} · {categoryLabel(item.category)}
            </p>
            <div className="item-detail__title-row">
              <h2 id="item-detail-title">{item.name}</h2>
              <div className="item-detail__actions">
                <FavoriteButton kind={kind} id={item.id} name={item.name} variant="labelled" />
                <ReportButton key={item.id} kind={kind} id={item.id} name={item.name} />
              </div>
            </div>
            {item.description && <p className="item-detail__description">{item.description}</p>}
            <ModelBadges {...item} />
            <StaleNotice lastActivityAt={item.last_activity_at} variant="banner" />
            {variants.length > 1 ? (
              <div className="item-detail__sources">
                <p className="item-detail__sources-title">
                  Found in {variants.length} places in this project
                </p>
                <ul>
                  {variants.map((variant) => (
                    <li key={variant.path}>
                      <span className="item-detail__tool">
                        {variant.tool === 'unknown' ? 'Other' : TOOL_LABELS[variant.tool]}
                      </span>
                      <a href={variant.html_url} target="_blank" rel="noreferrer noopener">
                        {variant.path}
                      </a>
                      {variant.last_commit_at && (
                        <span className="item-detail__updated">
                          {' '}
                          · updated {formatActivityDate(variant.last_commit_at)}
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="item-detail__source">
                <a href={item.html_url} target="_blank" rel="noreferrer noopener">
                  {item.path}
                </a>
                {lastChangeAt && (
                  <span className="item-detail__updated">
                    {' '}
                    · updated {formatActivityDate(lastChangeAt)}
                  </span>
                )}
              </p>
            )}
            <InstallPanel item={item} />
          </header>
          {item.workflow && <WorkflowDetailsList workflow={item.workflow} />}
          {entries.length > 0 && (
            <section aria-label="Definition metadata">
              <dl className="frontmatter">
                {entries.map(([key, value]) => (
                  <div key={key}>
                    <dt>{key}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
          <section aria-label="Definition text">
            {item.body ? (
              <Suspense
                fallback={
                  <output className="skeleton-region">
                    <span className="visually-hidden">Loading text…</span>
                    <MarkdownSkeletonLines />
                  </output>
                }
              >
                <MarkdownContent>{item.body}</MarkdownContent>
              </Suspense>
            ) : (
              <p className="state">This definition has no body text.</p>
            )}
          </section>
        </article>
      )}
    </QueryState>
  )
}
