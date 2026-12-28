import { useId, useState, type SubmitEvent } from 'react'

import { type ScanQueryRead, useUpdateScanQuery } from '../../api/scanQueries'
import { ScanQueryError } from './ScanQueryError'
import { ScanQueryInput } from './ScanQueryInput'

interface EditScanQueryFormProps {
  query: ScanQueryRead
  /** Called when the text was saved, or editing was cancelled. */
  onDone: () => void
}

/** Changes the text of a query, in its place in the list. */
export function EditScanQueryForm({ query, onDone }: Readonly<EditScanQueryFormProps>) {
  const id = useId()
  const update = useUpdateScanQuery(query.id)
  const [text, setText] = useState(query.query)
  const trimmed = text.trim()

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    update.mutate({ query: trimmed }, { onSuccess: onDone })
  }

  return (
    <form className="scan-query-card__edit" onSubmit={submit}>
      <label htmlFor={id} className="visually-hidden">
        Query
      </label>
      <div className="scan-query-form">
        <ScanQueryInput id={id} value={text} onChange={setText} autoFocus />
        <button
          type="submit"
          className="btn btn--primary"
          disabled={!trimmed || trimmed === query.query || update.isPending}
        >
          {update.isPending ? 'Saving…' : 'Save'}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          Cancel
        </button>
      </div>
      <p className="scan-query-add__hint">
        The next scan deletes the items that no query matches any more.
      </p>
      <ScanQueryError error={update.error} />
    </form>
  )
}
