import { useState } from 'react'

import { useReports } from '../api/reports'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import { ReportCard } from '../features/itemReports/ReportCard'
import { REPORTS_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

const PAGE_SIZE = 20

/** Every report visitors sent, a section of the admin page. Rendered behind `RequireAuth`. */
export function ReportsPage() {
  usePageMeta(REPORTS_META)
  const [page, setPage] = useState(1)
  const reports = useReports({ page, pageSize: PAGE_SIZE })

  return (
    <>
      <h2 className="admin__title">Reports</h2>
      <p className="admin__lead">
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
    </>
  )
}
