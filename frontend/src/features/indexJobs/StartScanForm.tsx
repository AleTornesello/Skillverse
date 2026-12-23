import { useState, type SubmitEvent } from 'react'

import { ApiError } from '../../api/client'
import { type ScanOptions, useStartScan } from '../../api/indexJobs'
import { ScanNumberField } from './ScanNumberField'

interface StartScanFormProps {
  options: ScanOptions
  onStarted: () => void
}

/** The number in a field, or `undefined` when it is empty (the API's default applies). */
function numberIn(value: string): number | undefined {
  return value === '' ? undefined : Number(value)
}

/** Which queries a scan searches, and which result pages it reads. */
export function StartScanForm({ options, onStarted }: Readonly<StartScanFormProps>) {
  const start = useStartScan()
  const all = options.queries.map((_, index) => index)
  const [queries, setQueries] = useState(all)
  const [startPage, setStartPage] = useState('')
  const [pages, setPages] = useState('')
  const [pageSize, setPageSize] = useState('')
  const size = Math.min(
    Math.max(numberIn(pageSize) ?? options.default_page_size, 1),
    options.max_page_size,
  )
  const lastPage = Math.max(Math.floor(options.max_results / size), 1)

  function toggle(index: number, checked: boolean) {
    setQueries((current) =>
      all.filter((other) => (other === index ? checked : current.includes(other))),
    )
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    start.mutate(
      {
        queries: queries.length === all.length ? undefined : queries,
        startPage: numberIn(startPage),
        pages: numberIn(pages),
        pageSize: numberIn(pageSize),
      },
      { onSuccess: onStarted },
    )
  }

  return (
    <form onSubmit={submit}>
      <fieldset className="start-scan__queries">
        <legend>Queries to search</legend>
        {options.queries.map((query, index) => (
          <label key={query} className="checkbox">
            <input
              type="checkbox"
              checked={queries.includes(index)}
              onChange={(event) => {
                toggle(index, event.target.checked)
              }}
            />
            <code>{query}</code>
          </label>
        ))}
      </fieldset>
      <div className="start-scan__pagination">
        <ScanNumberField
          label="Start page"
          hint="Empty: where the last scan stopped"
          max={lastPage}
          value={startPage}
          onChange={setStartPage}
        />
        <ScanNumberField
          label="Pages per query"
          hint={`Empty: ${String(options.default_pages)}`}
          max={options.max_pages}
          value={pages}
          onChange={setPages}
        />
        <ScanNumberField
          label="Results per page"
          hint={`Empty: ${String(options.default_page_size)}`}
          max={options.max_page_size}
          value={pageSize}
          onChange={setPageSize}
        />
      </div>
      <div className="start-scan__actions">
        <button
          type="submit"
          className="btn btn--primary"
          disabled={start.isPending || queries.length === 0}
        >
          {start.isPending ? 'Starting…' : 'Start scan'}
        </button>
        {queries.length === 0 && <p className="state--inline">Pick at least one query.</p>}
        {start.isSuccess && (
          <p className="state--inline" role="status">
            Scan started. It shows up in the list in a few seconds.
          </p>
        )}
        {start.isError && (
          <p className="state--inline state--error" role="alert">
            {start.error instanceof ApiError
              ? start.error.message
              : 'Something went wrong. Please try again.'}
          </p>
        )}
      </div>
    </form>
  )
}
