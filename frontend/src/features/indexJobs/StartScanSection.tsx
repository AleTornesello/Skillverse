import { useId } from 'react'

import { useScanOptions } from '../../api/indexJobs'
import { QueryState } from '../../components/QueryState'
import { StartScanForm } from './StartScanForm'

/** Lets admins start a scan by hand. Calls `onStarted` once the API accepted it. */
export function StartScanSection({ onStarted }: Readonly<{ onStarted: () => void }>) {
  const titleId = useId()
  const options = useScanOptions()

  return (
    <section className="start-scan surface" aria-labelledby={titleId}>
      <h2 id={titleId} className="start-scan__title">
        Start a scan
      </h2>
      <QueryState
        isPending={options.isPending}
        error={options.error}
        isEmpty={options.data?.queries.length === 0}
        loadingLabel="Loading scan options…"
        emptyLabel="No search query is configured."
      >
        {options.data && <StartScanForm options={options.data} onStarted={onStarted} />}
      </QueryState>
    </section>
  )
}
