import { Skeleton } from '../../components/Skeleton'
import { ItemDetailSkeleton } from './ItemDetailSkeleton'
import { RepositoryItemsNavSkeleton } from './RepositoryItemsNavSkeleton'

/** Placeholder for the whole project page: header, tabs, side list and item detail. */
export function RepositoryPageSkeleton({ label }: Readonly<{ label: string }>) {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">{label}</span>
      <div aria-hidden="true">
        <div className="repo-header">
          <Skeleton width="4rem" height="0.75rem" />
          <Skeleton width="22rem" height="2.25rem" />
          <Skeleton width="30rem" height="1.125rem" />
          <div className="repo-header__meta">
            <Skeleton width="3.5rem" height="1.5rem" className="skeleton--pill" />
            <Skeleton width="5rem" height="1.5rem" className="skeleton--pill" />
            <Skeleton width="8.5rem" height="2.5rem" />
          </div>
        </div>
        <div className="tabs skeleton-tabs">
          <Skeleton width="6rem" height="1.25rem" />
          <Skeleton width="6rem" height="1.25rem" />
        </div>
        <RepositoryItemsSkeleton label="" />
      </div>
    </output>
  )
}

/** Placeholder for the side list and the selected item, while a tab's items load. */
export function RepositoryItemsSkeleton({ label }: Readonly<{ label: string }>) {
  return (
    <div className="repo-layout">
      <aside>
        <Skeleton height="2.75rem" className="repo-list-toggle-skeleton" />
        <div className="repo-list repo-list--collapsed">
          <RepositoryItemsNavSkeleton />
        </div>
      </aside>
      <ItemDetailSkeleton label={label} />
    </div>
  )
}
