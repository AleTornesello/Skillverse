import { useId } from 'react'

/** The Skillverse logo mark: a four-point spark on a gradient tile. */
export function BrandMark({ size = 28 }: Readonly<{ size?: number }>) {
  const gradientId = useId()
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#6d44f0" />
          <stop offset="0.6" stopColor="#0b8fb0" />
          <stop offset="1" stopColor="#c02e8f" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="9" fill={`url(#${gradientId})`} />
      <path
        fill="#fff"
        d="M16 5.5c.9 5.4 2.9 8.6 10.5 10.5-7.6 1.9-9.6 5.1-10.5 10.5-.9-5.4-2.9-8.6-10.5-10.5C13.1 14.1 15.1 10.9 16 5.5Z"
      />
    </svg>
  )
}
