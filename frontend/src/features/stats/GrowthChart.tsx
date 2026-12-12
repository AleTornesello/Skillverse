import { useId, useState, type KeyboardEvent, type PointerEvent } from 'react'

import type { GrowthPoint } from '../../api/stats'
import { nearestIndex, niceTicks } from '../../lib/chart'
import { formatCompact, formatCount } from '../../lib/stats'

const WIDTH = 1000
const HEIGHT = 240
const DATE = new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const DATE_LONG = new Intl.DateTimeFormat('en', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})

function itemsOf(point: GrowthPoint): number {
  return point.skills + point.agents + point.workflows
}

function weekLabel(point: GrowthPoint): string {
  return `Week of ${DATE_LONG.format(new Date(point.week_start))}`
}

/** Total items in the catalog week by week, with a per-kind breakdown on hover. */
export function GrowthChart({ points }: Readonly<{ points: GrowthPoint[] }>) {
  const [active, setActive] = useState<number | null>(null)
  const tableId = useId()
  const totals = points.map(itemsOf)
  const ticks = niceTicks(Math.max(0, ...totals))
  const top = ticks.at(-1) ?? 1
  const x = (index: number) =>
    points.length <= 1 ? WIDTH / 2 : (index / (points.length - 1)) * WIDTH
  const y = (value: number) => HEIGHT - (top > 0 ? (value / top) * HEIGHT : 0)
  const line = totals.map((total, i) => `${i === 0 ? 'M' : 'L'}${String(x(i))},${String(y(total))}`)
  const path = line.join(' ')
  const area = `${path} L${String(x(points.length - 1))},${String(HEIGHT)} L${String(x(0))},${String(HEIGHT)} Z`
  const first = points[0]
  const last = points.at(-1)
  const shown = active === null ? undefined : points[active]

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    setActive(nearestIndex((event.clientX - box.left) / box.width, points.length))
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const current = active ?? points.length - 1
    if (event.key === 'ArrowLeft') setActive(Math.max(0, current - 1))
    else if (event.key === 'ArrowRight') setActive(Math.min(points.length - 1, current + 1))
    else if (event.key === 'Home') setActive(0)
    else if (event.key === 'End') setActive(points.length - 1)
    else return
    event.preventDefault()
  }

  if (first === undefined || last === undefined) {
    return <p className="stats-panel__empty">No growth to show yet.</p>
  }

  return (
    <div className="growth-chart">
      <div className="growth-chart__frame">
        <div className="growth-chart__axis" aria-hidden="true">
          {ticks.map((tick) => (
            <span key={tick} style={{ bottom: `${String((tick / top) * 100)}%` }}>
              {formatCompact(tick)}
            </span>
          ))}
        </div>
        <div
          className="growth-chart__plot"
          role="img"
          aria-label={`Items in the catalog, weekly: ${formatCount(totals[0] ?? 0)} in the week of ${DATE_LONG.format(new Date(first.week_start))}, ${formatCount(totals.at(-1) ?? 0)} now. Use the arrow keys to read each week; the table below lists them all.`}
          aria-describedby={tableId}
          tabIndex={0}
          onPointerMove={onPointerMove}
          onPointerLeave={() => {
            setActive(null)
          }}
          onKeyDown={onKeyDown}
          onBlur={() => {
            setActive(null)
          }}
        >
          {ticks.map((tick) => (
            <span
              key={tick}
              className="growth-chart__grid"
              style={{ bottom: `${String((tick / top) * 100)}%` }}
            />
          ))}
          <svg viewBox={`0 0 ${String(WIDTH)} ${String(HEIGHT)}`} preserveAspectRatio="none">
            <path d={area} className="growth-chart__area" />
            <path d={path} className="growth-chart__line" vectorEffect="non-scaling-stroke" />
          </svg>
          {points.length === 1 && (
            <span
              className="growth-chart__marker"
              style={{ left: '50%', bottom: `${String((itemsOf(first) / top) * 100)}%` }}
            />
          )}
          {shown !== undefined && active !== null && (
            <>
              <span
                className="growth-chart__crosshair"
                style={{ left: `${String((x(active) / WIDTH) * 100)}%` }}
              />
              <span
                className="growth-chart__marker"
                style={{
                  left: `${String((x(active) / WIDTH) * 100)}%`,
                  bottom: `${String((itemsOf(shown) / top) * 100)}%`,
                }}
              />
              <div
                className={`growth-chart__tooltip${x(active) > WIDTH / 2 ? ' growth-chart__tooltip--left' : ''}`}
                style={{ left: `${String((x(active) / WIDTH) * 100)}%` }}
                role="status"
              >
                <strong>{weekLabel(shown)}</strong>
                <span className="growth-chart__tooltip-total">
                  {formatCount(itemsOf(shown))} items
                </span>
                <dl>
                  <dt>Agents</dt>
                  <dd>{formatCount(shown.agents)}</dd>
                  <dt>Skills</dt>
                  <dd>{formatCount(shown.skills)}</dd>
                  <dt>Workflows</dt>
                  <dd>{formatCount(shown.workflows)}</dd>
                  <dt>Repositories</dt>
                  <dd>{formatCount(shown.repositories)}</dd>
                </dl>
              </div>
            </>
          )}
        </div>
      </div>
      <div className="growth-chart__dates" aria-hidden="true">
        <span>{DATE.format(new Date(first.week_start))}</span>
        {points.length > 1 && <span>{DATE.format(new Date(last.week_start))}</span>}
      </div>
      <details className="growth-chart__table">
        <summary>Show as a table</summary>
        <table id={tableId}>
          <thead>
            <tr>
              <th scope="col">Week</th>
              <th scope="col">Items</th>
              <th scope="col">Agents</th>
              <th scope="col">Skills</th>
              <th scope="col">Workflows</th>
              <th scope="col">Repositories</th>
            </tr>
          </thead>
          <tbody>
            {points.map((point) => (
              <tr key={point.week_start}>
                <th scope="row">{DATE_LONG.format(new Date(point.week_start))}</th>
                <td>{formatCount(itemsOf(point))}</td>
                <td>{formatCount(point.agents)}</td>
                <td>{formatCount(point.skills)}</td>
                <td>{formatCount(point.workflows)}</td>
                <td>{formatCount(point.repositories)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  )
}
