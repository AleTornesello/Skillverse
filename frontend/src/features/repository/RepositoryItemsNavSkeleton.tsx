import { Skeleton } from '../../components/Skeleton'

const GROUPS = [3, 4, 2]

/** Placeholder shaped like `RepositoryItemsNav`: category headings with item rows. */
export function RepositoryItemsNavSkeleton() {
  return (
    <div className="repo-nav" aria-hidden="true">
      {GROUPS.map((rows, group) => (
        <div key={group} className="repo-nav__group">
          <Skeleton width="6rem" height="0.75rem" className="skeleton-nav__category" />
          <div className="skeleton-nav__rows">
            {Array.from({ length: rows }, (_, row) => (
              <Skeleton
                key={row}
                width={`${String(55 + (((group + 1) * (row + 2) * 11) % 40))}%`}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
