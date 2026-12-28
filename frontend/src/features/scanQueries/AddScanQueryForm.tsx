import { useId, useState, type SubmitEvent } from 'react'

import { useCreateScanQuery } from '../../api/scanQueries'
import { ScanQueryError } from './ScanQueryError'
import { ScanQueryInput } from './ScanQueryInput'

/** Adds a query, which the next scan searches. */
export function AddScanQueryForm() {
  const id = useId()
  const create = useCreateScanQuery()
  const [query, setQuery] = useState('')

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    create.mutate(query.trim(), {
      onSuccess: () => {
        setQuery('')
      },
    })
  }

  return (
    <form className="scan-query-add surface" onSubmit={submit}>
      <label htmlFor={id}>Add a query</label>
      <div className="scan-query-form">
        <ScanQueryInput id={id} value={query} onChange={setQuery} />
        <button
          type="submit"
          className="btn btn--primary"
          disabled={!query.trim() || create.isPending}
        >
          {create.isPending ? 'Adding…' : 'Add query'}
        </button>
      </div>
      <p className="scan-query-add__hint">
        A GitHub code search. <code>path:</code>, <code>filename:</code> and <code>extension:</code>{' '}
        also decide which files of a repository are indexed.
      </p>
      <ScanQueryError error={create.error} />
    </form>
  )
}
