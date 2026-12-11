import { Skeleton } from '../../components/Skeleton'

/** Placeholder shaped like `ItemDetail`: title, description, chips, source, then text lines. */
export function ItemDetailSkeleton({ label }: Readonly<{ label: string }>) {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">{label}</span>
      <div className="item-detail surface" aria-hidden="true">
        <div className="item-detail__header">
          <Skeleton width="10rem" height="0.75rem" />
          <Skeleton width="45%" height="1.75rem" />
          <div className="skeleton-lines">
            <Skeleton />
            <Skeleton width="80%" />
          </div>
          <div className="card__chips">
            <Skeleton width="7rem" height="1.5rem" className="skeleton--pill" />
            <Skeleton width="6rem" height="1.5rem" className="skeleton--pill" />
          </div>
          <Skeleton width="18rem" height="0.75rem" />
        </div>
        <MarkdownSkeletonLines />
      </div>
    </output>
  )
}

/** Paragraph-like lines standing in for the definition text. */
export function MarkdownSkeletonLines() {
  return (
    <div className="skeleton-text" aria-hidden="true">
      <Skeleton width="35%" height="1.25rem" />
      <Skeleton />
      <Skeleton />
      <Skeleton width="90%" />
      <Skeleton width="60%" />
      <Skeleton width="30%" height="1.125rem" />
      <Skeleton />
      <Skeleton width="85%" />
      <Skeleton width="70%" />
    </div>
  )
}
