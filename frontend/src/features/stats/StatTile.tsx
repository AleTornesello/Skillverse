import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { formatCompact, formatCount } from '../../lib/stats'

interface StatTileProps {
  label: string
  value: number
  /** A short line under the number, e.g. "in 24 categories". */
  detail?: ReactNode
  /** Makes the whole tile a link, e.g. to the kind's listing. */
  to?: string
}

/** One headline number. */
export function StatTile({ label, value, detail, to }: Readonly<StatTileProps>) {
  const content = (
    <>
      <span className="stat-tile__label">{label}</span>
      <span className="stat-tile__value" title={formatCount(value)}>
        {formatCompact(value)}
      </span>
      {detail !== undefined && <span className="stat-tile__detail">{detail}</span>}
    </>
  )
  if (to === undefined) return <div className="stat-tile surface">{content}</div>
  return (
    <Link to={to} className="stat-tile surface surface--interactive">
      {content}
    </Link>
  )
}
