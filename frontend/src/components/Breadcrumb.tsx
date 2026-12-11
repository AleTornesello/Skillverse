import { Fragment } from 'react'
import { Link } from 'react-router'

export interface Crumb {
  label: string
  to?: string
}

/** A breadcrumb trail. The last crumb (without `to`) is the current page. */
export function Breadcrumb({ crumbs }: Readonly<{ crumbs: Crumb[] }>) {
  return (
    <nav aria-label="Breadcrumb" className="breadcrumb">
      {crumbs.map((crumb, index) => (
        // Labels can repeat (an item may share its category's name); targets are unique.
        <Fragment key={crumb.to ?? `current:${crumb.label}`}>
          {index > 0 && (
            <span className="breadcrumb__separator" aria-hidden="true">
              /
            </span>
          )}
          {crumb.to ? (
            <Link to={crumb.to} className="breadcrumb__crumb" title={crumb.label}>
              {crumb.label}
            </Link>
          ) : (
            <span className="breadcrumb__crumb" aria-current="page" title={crumb.label}>
              {crumb.label}
            </span>
          )}
        </Fragment>
      ))}
    </nav>
  )
}
