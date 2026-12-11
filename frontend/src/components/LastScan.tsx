import { useLatestIndexJob } from '../api/indexJobs'
import { formatDateTime, formatRelativeTime } from '../lib/relativeTime'

/** When the catalog was last refreshed from GitHub. Hidden until a scan has finished. */
export function LastScan() {
  const { data } = useLatestIndexJob()
  if (!data) return null

  const finishedAt = new Date(data.finished_at)
  if (Number.isNaN(finishedAt.getTime())) return null
  const absolute = formatDateTime(finishedAt)

  return (
    <p className="last-scan" title={`Last scan: ${absolute}`}>
      <svg
        className="last-scan__icon"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M13.5 8a5.5 5.5 0 1 1-1.6-3.9M13.5 2.5v2.2h-2.2" />
        <path d="M8 5v3l2 1.5" />
      </svg>
      <span className="last-scan__label">Last scan</span>{' '}
      <time dateTime={data.finished_at}>{formatRelativeTime(finishedAt)}</time>
    </p>
  )
}
