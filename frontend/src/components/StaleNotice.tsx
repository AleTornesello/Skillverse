import { formatActivityDate, isStale, STALE_AFTER_MONTHS } from '../lib/activity'

interface StaleNoticeProps {
  lastActivityAt: string | null | undefined
  /** `badge` for list cards, `banner` for the detail page. */
  variant: 'badge' | 'banner'
}

/** Warns that an item's file has not been touched on GitHub for months, so it may be outdated.
 * Renders nothing for recent items or when the last change is unknown. */
export function StaleNotice({ lastActivityAt, variant }: Readonly<StaleNoticeProps>) {
  if (!isStale(lastActivityAt)) return null
  const date = formatActivityDate(lastActivityAt)
  if (variant === 'badge') {
    return (
      <p className="stale-badge">
        <span aria-hidden="true">⚠</span> Not updated since {date}
      </p>
    )
  }
  return (
    <p className="stale-banner" role="note">
      <span aria-hidden="true">⚠</span> This file was last updated on {date}, more than{' '}
      {STALE_AFTER_MONTHS} months ago. It may be outdated.
    </p>
  )
}
