import { useState } from 'react'

import { useScanQueries } from '../api/scanQueries'
import { Pagination } from '../components/Pagination'
import { QueryState } from '../components/QueryState'
import { AddScanQueryForm } from '../features/scanQueries/AddScanQueryForm'
import { ScanQueryCard } from '../features/scanQueries/ScanQueryCard'
import { SCAN_QUERIES_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

const PAGE_SIZE = 20

/** The GitHub searches that scans run, a section of the admin page. Rendered behind `RequireAuth`. */
export function ScanQueriesPage() {
  usePageMeta(SCAN_QUERIES_META)
  const [page, setPage] = useState(1)
  const queries = useScanQueries({ page, pageSize: PAGE_SIZE })

  return (
    <>
      <h2 className="admin__title">Queries</h2>
      <p className="admin__lead">
        The GitHub searches that scans run to find repositories. Scans skip a disabled query but
        keep the items it found.
      </p>
      <AddScanQueryForm />
      <QueryState
        isPending={queries.isPending}
        error={queries.error}
        isEmpty={queries.data?.total === 0}
        loadingLabel="Loading queries…"
        emptyLabel="There are no queries. Scans cannot run until you add one."
      >
        {queries.data && (
          <>
            <ul className="scan-query-list">
              {queries.data.items.map((query) => (
                <ScanQueryCard key={query.id} query={query} />
              ))}
            </ul>
            <Pagination
              page={queries.data.page}
              pageSize={queries.data.page_size}
              total={queries.data.total}
              onChange={setPage}
            />
          </>
        )}
      </QueryState>
    </>
  )
}
