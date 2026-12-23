import type { QueryTrace } from '../../api/indexJobs'
import { formatDuration, formatTime } from '../../lib/relativeTime'
import { StatusBadge } from './StatusBadge'

const NONE = '–'

function pagesRead({ first_page: first, pages_read: count }: QueryTrace): string {
  if (!first || !count) return NONE
  return count === 1 ? String(first) : `${String(first)}–${String(first + count - 1)}`
}

/** Why the query did not finish, if it did not. */
function explanation({ status, error }: QueryTrace): string | null {
  if (!error) return null
  return status === 'skipped'
    ? `Not started: ${error}.`
    : `${error}. The next scan searches these results again.`
}

export function QueryTraceRow({ trace }: Readonly<{ trace: QueryTrace }>) {
  const { started_at: started, finished_at: finished } = trace
  const reason = explanation(trace)
  return (
    <tr>
      <th scope="row" className="query-traces__query">
        <code>{trace.query}</code>
        {reason && <span className="query-traces__reason">{reason}</span>}
      </th>
      <td>
        <StatusBadge status={trace.status} />
      </td>
      <td>{started ? <time dateTime={started}>{formatTime(new Date(started))}</time> : NONE}</td>
      <td>{started && finished ? formatDuration(new Date(started), new Date(finished)) : NONE}</td>
      <td>{pagesRead(trace)}</td>
      <td>{trace.total_results?.toLocaleString() ?? NONE}</td>
      {/* Counted while the query runs, so only final once it has ended. */}
      <td>{finished ? trace.repositories_found.toLocaleString() : NONE}</td>
    </tr>
  )
}
