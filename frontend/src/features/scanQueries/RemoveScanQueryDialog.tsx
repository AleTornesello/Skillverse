import { useRef } from 'react'

import { type ScanQueryRead, useDeleteScanQuery } from '../../api/scanQueries'
import { Dialog } from '../../components/Dialog'
import { ScanQueryError } from './ScanQueryError'

interface RemoveScanQueryDialogProps {
  query: ScanQueryRead
  onClose: () => void
}

/** Asks before removing a query, as its items go with it. */
export function RemoveScanQueryDialog({ query, onClose }: Readonly<RemoveScanQueryDialogProps>) {
  const dialog = useRef<HTMLDialogElement>(null)
  const remove = useDeleteScanQuery(query.id)

  function close() {
    dialog.current?.close()
  }

  return (
    <Dialog ref={dialog} title="Remove this query?" onClose={onClose}>
      <p className="dialog__text">
        <code>{query.query}</code>
      </p>
      <p className="dialog__text">
        The next scan deletes every item that no other query matches. To stop searching it but keep
        its items, disable it instead.
      </p>
      <ScanQueryError error={remove.error} />
      <div className="dialog__actions">
        <button type="button" className="btn btn--ghost" onClick={close}>
          Cancel
        </button>
        <button
          type="button"
          className="btn btn--danger"
          disabled={remove.isPending}
          onClick={() => {
            remove.mutate(undefined, { onSuccess: close })
          }}
        >
          {remove.isPending ? 'Removing…' : 'Remove query'}
        </button>
      </div>
    </Dialog>
  )
}
