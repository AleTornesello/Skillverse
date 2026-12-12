import { formatCount, formatShare } from '../../lib/stats'

export interface BarListEntry {
  key: string
  label: string
  count: number
}

interface BarListProps {
  title: string
  /** One line under the title saying what is counted. */
  description: string
  entries: BarListEntry[]
  /** What each share is a part of (e.g. every item); defaults to the sum of the entries. */
  total?: number
  emptyLabel?: string
}

/** A ranked list of counts, each with a bar scaled to the largest one. */
export function BarList({
  title,
  description,
  entries,
  total,
  emptyLabel = 'Nothing counted yet.',
}: Readonly<BarListProps>) {
  const max = Math.max(0, ...entries.map((entry) => entry.count))
  const whole = total ?? entries.reduce((sum, entry) => sum + entry.count, 0)
  return (
    <section className="stats-panel surface" aria-label={title}>
      <h2 className="stats-panel__title">{title}</h2>
      <p className="stats-panel__description">{description}</p>
      {entries.length === 0 ? (
        <p className="stats-panel__empty">{emptyLabel}</p>
      ) : (
        <ol className="bar-list">
          {entries.map((entry) => {
            const share = formatShare(entry.count, whole)
            return (
              <li
                key={entry.key}
                className="bar-list__row"
                title={`${entry.label}: ${formatCount(entry.count)} (${share})`}
              >
                <span className="bar-list__label">{entry.label}</span>
                <span className="bar-list__value">{formatCount(entry.count)}</span>
                <span className="bar-list__track" aria-hidden="true">
                  <span
                    className="bar-list__bar"
                    style={{ width: `${String(max > 0 ? (entry.count / max) * 100 : 0)}%` }}
                  />
                </span>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
