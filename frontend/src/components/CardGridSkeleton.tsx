import { Skeleton } from './Skeleton'

interface CardGridSkeletonProps {
  label: string
  count?: number
}

/** Placeholder item cards, shaped like `ItemCard`, while a list of items loads. */
export function CardGridSkeleton({ label, count = 6 }: Readonly<CardGridSkeletonProps>) {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">{label}</span>
      <ul className="card-grid" aria-hidden="true">
        {Array.from({ length: count }, (_, index) => (
          <li key={index}>
            <div className="card surface">
              <Skeleton width={`${String(40 + ((index * 13) % 30))}%`} height="1.25rem" />
              <Skeleton width="35%" height="0.75rem" />
              <div className="skeleton-lines">
                <Skeleton />
                <Skeleton />
                <Skeleton width="70%" />
              </div>
              <div className="card__chips">
                <Skeleton width="6rem" height="1.5rem" className="skeleton--pill" />
                <Skeleton width="5rem" height="1.5rem" className="skeleton--pill" />
              </div>
            </div>
          </li>
        ))}
      </ul>
    </output>
  )
}
