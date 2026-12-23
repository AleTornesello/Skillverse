import type { IndexJobStatus, QueryTraceStatus } from '../../api/indexJobs'
import { STATUS_LABELS } from './statusLabels'

const CLASS_NAMES: Partial<Record<IndexJobStatus | QueryTraceStatus, string>> = {
  succeeded: 'badge badge--success',
  partial: 'badge badge--warning',
  failed: 'badge badge--danger',
  skipped: 'badge badge--dashed',
}

/** How a scan, or one of its queries, is going or ended. */
export function StatusBadge({ status }: Readonly<{ status: IndexJobStatus | QueryTraceStatus }>) {
  return <span className={CLASS_NAMES[status] ?? 'badge'}>{STATUS_LABELS[status]}</span>
}
