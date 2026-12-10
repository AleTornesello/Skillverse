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
        <Fragment key={crumb.label}>
          {index > 0 && (
            <span className="breadcrumb__separator" aria-hidden="true">
              /
            </span>
          )}
          {crumb.to ? (
            <Link to={crumb.to}>{crumb.label}</Link>
          ) : (
            <span aria-current="page">{crumb.label}</span>
          )}
        </Fragment>
      ))}
    </nav>
  )
}
