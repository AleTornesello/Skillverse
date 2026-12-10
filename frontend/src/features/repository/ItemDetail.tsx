import { lazy, Suspense } from 'react'

import { useItem, type ItemKind } from '../../api/catalog'
import { ModelBadges } from '../../components/ModelBadges'
import { QueryState } from '../../components/QueryState'
import { categoryLabel, KIND_LABELS } from '../../lib/catalog'

// The Markdown renderer is large, so it is loaded only when a definition is shown.
const MarkdownContent = lazy(() =>
  import('../../components/MarkdownContent').then((m) => ({ default: m.MarkdownContent })),
)

/** The full text of one skill or agent, with its metadata. */
export function ItemDetail({ kind, id }: Readonly<{ kind: ItemKind; id: string }>) {
  const { data: item, isPending, error } = useItem(kind, id)
  const entries = Object.entries(item?.frontmatter ?? {})

  return (
    <QueryState
      isPending={isPending}
      error={error}
      loadingLabel={`Loading ${KIND_LABELS[kind].singular.toLowerCase()}…`}
    >
      {item && (
        <article className="item-detail" aria-labelledby="item-detail-title">
          <header className="item-detail__header">
            <p className="item-detail__eyebrow">
              {KIND_LABELS[kind].singular} · {categoryLabel(item.category)}
            </p>
            <h2 id="item-detail-title">{item.name}</h2>
            {item.description && <p className="item-detail__description">{item.description}</p>}
            <ModelBadges model_family={item.model_family} model={item.model} tool={item.tool} />
            <p className="item-detail__source">
              <a href={item.html_url} target="_blank" rel="noreferrer noopener">
                {item.path}
              </a>
            </p>
          </header>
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
              <Suspense fallback={<p className="state">Loading text…</p>}>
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
