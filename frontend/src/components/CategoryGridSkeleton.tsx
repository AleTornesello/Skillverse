import { Skeleton } from './Skeleton'

interface CategoryGridSkeletonProps {
  label: string
  count?: number
}

const CHIP_WIDTHS = ['9rem', '6rem', '7rem', '8rem', '5rem']

/** Placeholder category cards, shaped like the real grid, while categories load. */
export function CategoryGridSkeleton({ label, count = 9 }: Readonly<CategoryGridSkeletonProps>) {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">{label}</span>
      <ul className="category-grid" aria-hidden="true">
        {Array.from({ length: count }, (_, index) => (
          <li key={index}>
            <div className="category-card category-color" data-neutral="">
              <div className="category-card__header">
                <Skeleton width="2.75rem" height="2.75rem" className="skeleton--icon" />
                <span className="category-label">
                  <Skeleton width={`${String(45 + ((index * 17) % 35))}%`} height="1.25rem" />
                  <Skeleton width="30%" />
                </span>
              </div>
              <div className="subcategories">
                {CHIP_WIDTHS.map((width) => (
                  <Skeleton key={width} width={width} height="2rem" className="skeleton--pill" />
                ))}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </output>
  )
}
