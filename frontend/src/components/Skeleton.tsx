interface SkeletonProps {
  width?: string
  height?: string
  className?: string
}

/** A shimmering placeholder bar standing in for content that is loading. */
export function Skeleton({
  width = '100%',
  height = '0.875rem',
  className = '',
}: Readonly<SkeletonProps>) {
  return <span className={`skeleton ${className}`.trim()} style={{ width, height }} />
}
