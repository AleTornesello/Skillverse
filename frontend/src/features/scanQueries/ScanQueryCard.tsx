import { useState } from 'react'

import { type ScanQueryRead, useUpdateScanQuery } from '../../api/scanQueries'
import { EditScanQueryForm } from './EditScanQueryForm'
import { RemoveScanQueryDialog } from './RemoveScanQueryDialog'
import { ScanQueryError } from './ScanQueryError'

/** One query, with the buttons to disable, edit and remove it. */
export function ScanQueryCard({ query }: Readonly<{ query: ScanQueryRead }>) {
  const toggle = useUpdateScanQuery(query.id)
  const [isEditing, setIsEditing] = useState(false)
  const [isRemoving, setIsRemoving] = useState(false)

  if (isEditing) {
    return (
      <li className="scan-query-card surface">
        <EditScanQueryForm
          query={query}
          onDone={() => {
            setIsEditing(false)
          }}
        />
      </li>
    )
  }

  return (
    <li
      className={`scan-query-card surface${query.enabled ? '' : ' scan-query-card--disabled'}`}
      aria-label={query.query}
    >
      <p className="scan-query-card__query">
        <code>{query.query}</code>
        <span className={`badge${query.enabled ? ' badge--accent' : ''}`}>
          {query.enabled ? 'Enabled' : 'Disabled'}
        </span>
      </p>
      <div className="scan-query-card__actions">
        <button
          type="button"
          className="btn"
          disabled={toggle.isPending}
          onClick={() => {
            toggle.mutate({ enabled: !query.enabled })
          }}
        >
          {query.enabled ? 'Disable' : 'Enable'}
        </button>
        <button
          type="button"
          className="btn btn--ghost"
          onClick={() => {
            setIsEditing(true)
          }}
        >
          Edit
        </button>
        <button
          type="button"
          className="btn btn--ghost"
          onClick={() => {
            setIsRemoving(true)
          }}
        >
          Remove
        </button>
      </div>
      <ScanQueryError error={toggle.error} />
      {isRemoving && (
        <RemoveScanQueryDialog
          query={query}
          onClose={() => {
            setIsRemoving(false)
          }}
        />
      )}
    </li>
  )
}
