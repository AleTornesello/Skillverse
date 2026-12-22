import type { IndexJobDetailRead, IndexJobStatus } from '../../api/indexJobs'
import { formatDateTime, formatDuration } from '../../lib/relativeTime'

const STATUS: Record<IndexJobStatus, { label: string; className: string }> = {
  running: { label: 'Running', className: 'badge' },
  succeeded: { label: 'Succeeded', className: 'badge badge--success' },
  partial: { label: 'Partial', className: 'badge badge--warning' },
  failed: { label: 'Failed', className: 'badge badge--danger' },
}

/** One scan: its counts and, below them, why it failed or stopped early. */
export function IndexJobRows({ job }: Readonly<{ job: IndexJobDetailRead }>) {
  const { stats } = job
  const status = STATUS[job.status]
  const startedAt = new Date(job.started_at)
  const counts = [
    ['found', stats.repositories_found],
    ['indexed', stats.repositories_indexed],
    ['unchanged', stats.repositories_unchanged],
    ['failed', stats.repositories_failed],
    ['pending', job.repositories_pending],
    ['saved', stats.items_upserted],
    ['removed', stats.items_removed],
  ] as const

  return (
    <>
      <tr className={job.error ? 'index-jobs__row--explained' : undefined}>
        <th scope="row">
          <time dateTime={job.started_at}>{formatDateTime(startedAt)}</time>
        </th>
        <td>
          <span className={status.className}>{status.label}</span>
        </td>
        <td>{job.finished_at ? formatDuration(startedAt, new Date(job.finished_at)) : '–'}</td>
        {counts.map(([name, count]) => (
          // Counts are only stored when the scan ends.
          <td key={name}>{job.status === 'running' ? '–' : count.toLocaleString()}</td>
        ))}
      </tr>
      {job.error && (
        <tr>
          <td colSpan={10} className="index-jobs__error">
            {job.error}
          </td>
        </tr>
      )}
    </>
  )
}
