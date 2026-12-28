import { useState } from 'react'

import { useReports } from '../api/reports'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import { ReportCard } from '../features/itemReports/ReportCard'
import { REPORTS_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

const PAGE_SIZE = 20

/** Every report visitors sent, for admins. Rendered behind `RequireAuth`. */
export function ReportsPage() {
  usePageMeta(REPORTS_META)
  const [page, setPage] = useState(1)
  const reports = useReports({ page, pageSize: PAGE_SIZE })

  return (
    <main className="page">
      <div className="page__header">
        <h1>Reports</h1>
      </div>
      <p className="page__lead">
        Problems visitors reported with agents, skills and workflows, newest first.
      </p>
      <QueryState
        isPending={reports.isPending}
        error={reports.error}
        isEmpty={reports.data?.items.length === 0}
        loadingLabel="Loading reports…"
        emptyLabel="No report has been sent yet."
      >
        {reports.data && (
          <>
            <ul className="report-list">
              {reports.data.items.map((report) => (
                <ReportCard key={report.id} report={report} />
              ))}
            </ul>
            <Pagination
              page={reports.data.page}
              pageSize={reports.data.page_size}
              total={reports.data.total}
              onChange={setPage}
            />
          </>
        )}
      </QueryState>
    </main>
  )
}
