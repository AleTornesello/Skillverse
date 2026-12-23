import type { IndexJobStatus, QueryTrace, QueryTraceStatus } from '../../api/indexJobs'

export const STATUS_LABELS: Record<IndexJobStatus | QueryTraceStatus, string> = {
  pending: 'Waiting',
  running: 'Running',
  succeeded: 'Succeeded',
  partial: 'Partial',
  failed: 'Failed',
  skipped: 'Skipped',
}

/** How many queries are in each state, e.g. "3 queries: 1 succeeded, 2 skipped". */
export function summarizeTraces(traces: QueryTrace[]): string {
  const counts = new Map<QueryTraceStatus, number>()
  for (const { status } of traces) counts.set(status, (counts.get(status) ?? 0) + 1)
  const states = [...counts].map(
    ([status, count]) => `${String(count)} ${STATUS_LABELS[status].toLowerCase()}`,
  )
  const queries = traces.length === 1 ? 'query' : 'queries'
  return `${String(traces.length)} ${queries}: ${states.join(', ')}`
}
