import { Breadcrumb, type Crumb } from './Breadcrumb'

interface BrowseHeaderProps {
  crumbs: Crumb[]
  title: string
}

/** Breadcrumb and title shared by the browsing pages. */
export function BrowseHeader({ crumbs, title }: Readonly<BrowseHeaderProps>) {
  return (
    <>
      <Breadcrumb crumbs={crumbs} />
      <div className="page__header">
        <h1>{title}</h1>
      </div>
    </>
  )
}
