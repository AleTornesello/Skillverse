import type { ModelFamily } from '../api/catalog'
import { Breadcrumb, type Crumb } from './Breadcrumb'
import { ModelFamilyFilter } from './ModelFamilyFilter'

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
      <Breadcrumb crumbs={crumbs} />
      <div className="page__header">
        <h1>{title}</h1>
        <ModelFamilyFilter value={modelFamily} onChange={onModelFamilyChange} />
      </div>
    </>
  )
}
