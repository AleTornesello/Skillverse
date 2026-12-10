import { Fragment } from 'react'
import { Link } from 'react-router'

import type { ModelFamily } from '../api/catalog'
import { ModelFamilyFilter } from './ModelFamilyFilter'

export interface Crumb {
  label: string
  to?: string
}

interface BrowseHeaderProps {
  crumbs: Crumb[]
  title: string
  modelFamily: ModelFamily | undefined
  onModelFamilyChange: (value: ModelFamily | undefined) => void
}

/** Breadcrumb, title and model filter shared by the browsing pages. */
export function BrowseHeader({
  crumbs,
  title,
  modelFamily,
  onModelFamilyChange,
}: Readonly<BrowseHeaderProps>) {
  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        {crumbs.map((crumb, index) => (
          <Fragment key={crumb.label}>
            {index > 0 && ' / '}
            {crumb.to ? (
              <Link to={crumb.to}>{crumb.label}</Link>
            ) : (
              <span aria-current="page">{crumb.label}</span>
            )}
          </Fragment>
        ))}
      </nav>
      <div className="page__header">
        <h1>{title}</h1>
        <ModelFamilyFilter value={modelFamily} onChange={onModelFamilyChange} />
      </div>
    </>
  )
}
