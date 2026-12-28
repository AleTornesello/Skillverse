import { useEffect, useId, useRef, useState } from 'react'

import type { ItemKind } from '../../api/catalog'
import { KIND_LABELS } from '../../lib/catalog'
import { ReportForm } from './ReportForm'

interface ReportDialogProps {
  kind: ItemKind
  id: string
  name: string
  onClose: () => void
}

/** A modal with the report form, then a thank-you note. Escape closes it. */
export function ReportDialog({ kind, id, name, onClose }: Readonly<ReportDialogProps>) {
  const titleId = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const [isSent, setIsSent] = useState(false)

  useEffect(() => {
    // Already open when React runs the effect twice in development.
    if (!dialog.current?.open) dialog.current?.showModal()
  }, [])

  // Closing the element, rather than only removing it, gives the focus back to the button.
  function close() {
    dialog.current?.close()
  }

  return (
    <dialog ref={dialog} className="report-dialog" aria-labelledby={titleId} onClose={onClose}>
      <h2 id={titleId} className="report-dialog__title">
        Report this {KIND_LABELS[kind].singular.toLowerCase()}
      </h2>
      {isSent ? (
        <>
          <p className="report-dialog__text" role="status">
            Thank you. Your report on <strong>{name}</strong> was sent.
          </p>
          <div className="report-dialog__actions">
            <button type="button" className="btn btn--primary" onClick={close}>
              Close
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="report-dialog__text">
            What is wrong with <strong>{name}</strong>?
          </p>
          <ReportForm
            kind={kind}
            id={id}
            onCancel={close}
            onSent={() => {
              setIsSent(true)
            }}
          />
        </>
      )}
    </dialog>
  )
}
