import { useState } from 'react'

import { useCurrentUser } from '../api/auth'
import { useIndexJobs } from '../api/indexJobs'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import { IndexJobsTable } from '../features/indexJobs/IndexJobsTable'
import { StartScanSection } from '../features/indexJobs/StartScanSection'
import { INDEX_JOBS_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

const PAGE_SIZE = 20

/** Every GitHub scan, for admins. Rendered behind `RequireAuth`. */
export function IndexJobsPage() {
  usePageMeta(INDEX_JOBS_META)
  const [page, setPage] = useState(1)
  const [startedAt, setStartedAt] = useState<number>()
  const { data: user } = useCurrentUser()
  const jobs = useIndexJobs({ page, pageSize: PAGE_SIZE, startedAt })

  return (
    <main className="page">
      <div className="page__header">
        <h1>Index jobs</h1>
      </div>
      <p className="page__lead">Every GitHub scan, newest first.</p>
      {user?.permissions.includes('index-jobs:run') && (
        <StartScanSection
          onStarted={() => {
            setStartedAt(Date.now())
            // Where the new scan shows up.
            setPage(1)
          }}
        />
      )}
      <QueryState
        isPending={jobs.isPending}
        error={jobs.error}
        isEmpty={jobs.data?.items.length === 0}
        loadingLabel="Loading index jobs…"
        emptyLabel="No scan has run yet."
      >
        {jobs.data && (
          <>
            <IndexJobsTable jobs={jobs.data.items} />
            <Pagination
              page={jobs.data.page}
              pageSize={jobs.data.page_size}
              total={jobs.data.total}
              onChange={setPage}
            />
          </>
        )}
      </QueryState>
    </main>
  )
}
