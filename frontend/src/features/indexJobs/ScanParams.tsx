import type { SearchParams } from '../../api/indexJobs'

function queriesLabel(queries: SearchParams['queries']): string {
  return queries ? queries.map((index) => `#${String(index)}`).join(', ') : 'all'
}

/** The query filter and pagination a scan ran with. */
export function ScanParams({ params }: Readonly<{ params: SearchParams }>) {
  const entries = [
    ['Queries', queriesLabel(params.queries)],
    ['Start page', params.start_page?.toLocaleString() ?? 'where the last scan stopped'],
    ['Pages per query', params.pages.toLocaleString()],
    ['Results per page', params.page_size.toLocaleString()],
  ] as const

  return (
    <dl className="scan-params" aria-label="Scan parameters">
      {entries.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}
