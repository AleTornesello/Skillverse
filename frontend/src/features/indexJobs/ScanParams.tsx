import type { SearchParams } from '../../api/indexJobs'

/** The query filter and pagination a scan ran with. */
export function ScanParams({ params }: Readonly<{ params: SearchParams }>) {
  const entries = [
    ['Queries', params.queries?.join(', ') ?? 'all'],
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
