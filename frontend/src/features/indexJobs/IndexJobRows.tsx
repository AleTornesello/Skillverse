import type { IndexJobDetailRead } from '../../api/indexJobs'
import { formatDateTime, formatDuration } from '../../lib/relativeTime'
import { QueryTraces } from './QueryTraces'
import { ScanParams } from './ScanParams'
import { StatusBadge } from './StatusBadge'

/** One scan: its counts and, below them, the parameters it ran with, why it failed or stopped early
 * and what each query did. */
export function IndexJobRows({ job }: Readonly<{ job: IndexJobDetailRead }>) {
  const { stats, search_params: params } = job
  const hasTraces = job.query_traces.length > 0
  const hasDetails = Boolean(params ?? job.error) || hasTraces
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
      <tr className={hasDetails ? 'index-jobs__row--explained' : undefined}>
        <th scope="row">
          <time dateTime={job.started_at}>{formatDateTime(startedAt)}</time>
        </th>
        <td>
          <StatusBadge status={job.status} />
        </td>
        <td>{job.finished_at ? formatDuration(startedAt, new Date(job.finished_at)) : '–'}</td>
        {counts.map(([name, count]) => (
          // Counts are only stored when the scan ends.
          <td key={name}>{job.status === 'running' ? '–' : count.toLocaleString()}</td>
        ))}
      </tr>
      {hasDetails && (
        <tr>
          <td colSpan={10} className="index-jobs__details">
            {params && <ScanParams params={params} />}
            {job.error && <p className="index-jobs__error">{job.error}</p>}
            {hasTraces && <QueryTraces traces={job.query_traces} />}
          </td>
        </tr>
      )}
    </>
  )
}
