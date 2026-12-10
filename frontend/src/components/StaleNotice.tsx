import {
  describeAge,
  formatActivityDate,
  isStale,
  monthsSince,
  STALE_AFTER_MONTHS,
} from '../lib/activity'

interface StaleNoticeProps {
  lastActivityAt: string | null | undefined
  /** `badge` (a chip) for list cards, `banner` for the detail page. */
  variant: 'badge' | 'banner'
}

/** Warns that an item's file has not been touched on GitHub for months, so it may be outdated.
 * Renders nothing for recent items or when the last change is unknown. */
export function StaleNotice({ lastActivityAt, variant }: Readonly<StaleNoticeProps>) {
  if (!isStale(lastActivityAt)) return null
  if (variant === 'badge') {
    return (
      <span
        className="badge badge--warning"
        title={`Not updated in more than ${String(STALE_AFTER_MONTHS)} months`}
      >
        <span aria-hidden="true">⚠</span> Outdated
      </span>
    )
  }
  const months = monthsSince(lastActivityAt) ?? STALE_AFTER_MONTHS
  return (
    <div className="stale-banner" role="note" aria-labelledby="stale-banner-title">
      <p id="stale-banner-title" className="stale-banner__title">
        <span aria-hidden="true">⚠</span> Outdated
      </p>
      <p>
        Last updated on GitHub on <strong>{formatActivityDate(lastActivityAt)}</strong> (
        {describeAge(months)}). Items not changed for more than {STALE_AFTER_MONTHS} months may no
        longer match how current tools and models work, so check it before you use it.
      </p>
    </div>
  )
}
