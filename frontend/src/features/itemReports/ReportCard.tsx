import { Link } from 'react-router'

import { type ReportRead, useMarkReport } from '../../api/reports'
import { KIND_LABELS, repositoryUrl } from '../../lib/catalog'
import { formatDateTime } from '../../lib/relativeTime'
import { REPORT_REASONS } from '../../lib/reports'

/** One report, for admins. It stays unread until its button is pressed. */
export function ReportCard({ report }: Readonly<{ report: ReportRead }>) {
  const mark = useMarkReport()
  const isRead = Boolean(report.read_at)
  const item = { id: report.item_id, kind: report.kind, repo_full_name: report.repo_full_name }

  return (
    <li className={`report-card surface${isRead ? '' : ' report-card--unread'}`}>
      <div className="report-card__body">
        <p className="report-card__badges">
          {!isRead && <span className="badge badge--accent">Unread</span>}
          <span className="badge">{REPORT_REASONS[report.reason].label}</span>
        </p>
        <h3 className="report-card__title">
          <Link to={repositoryUrl(item)}>{report.item_name}</Link>
        </h3>
        <p className="report-card__meta">
          {KIND_LABELS[report.kind].singular} in {report.repo_full_name} ·{' '}
          <time dateTime={report.updated_at}>{formatDateTime(new Date(report.updated_at))}</time>
        </p>
        {report.message && <p className="report-card__message">{report.message}</p>}
      </div>
      <div className="report-card__actions">
        <button
          type="button"
          className={`btn${isRead ? ' btn--ghost' : ''}`}
          disabled={mark.isPending}
          onClick={() => {
            mark.mutate({ id: report.id, read: !isRead })
          }}
        >
          {isRead ? 'Mark as unread' : 'Mark as read'}
        </button>
        {mark.isError && (
          <p className="state--inline state--error" role="alert">
            Could not update the report. Please try again.
          </p>
        )}
      </div>
    </li>
  )
}
