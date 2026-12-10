import { Skeleton } from './Skeleton'

interface CategoryGridSkeletonProps {
  label: string
  count?: number
}

/** Placeholder category tiles, shaped like the real grid, while categories load. */
export function CategoryGridSkeleton({ label, count = 12 }: Readonly<CategoryGridSkeletonProps>) {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">{label}</span>
      <ul className="category-grid" aria-hidden="true">
        {Array.from({ length: count }, (_, index) => (
          <li key={index}>
            <div className="category-tile surface">
              <Skeleton width={`${String(45 + ((index * 17) % 35))}%`} height="1.25rem" />
              <Skeleton width="30%" height="0.875rem" />
            </div>
          </li>
        ))}
      </ul>
    </output>
  )
}
