import { useRef, useState } from 'react'

import type { ItemKind } from '../../api/catalog'
import { Dialog } from '../../components/Dialog'
import { KIND_LABELS } from '../../lib/catalog'
import { ReportForm } from './ReportForm'

interface ReportDialogProps {
  kind: ItemKind
  id: string
  name: string
  onClose: () => void
}

/** A modal with the report form, then a thank-you note. */
export function ReportDialog({ kind, id, name, onClose }: Readonly<ReportDialogProps>) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [isSent, setIsSent] = useState(false)

  function close() {
    dialog.current?.close()
  }

  return (
    <Dialog
      ref={dialog}
      title={`Report this ${KIND_LABELS[kind].singular.toLowerCase()}`}
      onClose={onClose}
    >
      {isSent ? (
        <>
          <p className="dialog__text" role="status">
            Thank you. Your report on <strong>{name}</strong> was sent.
          </p>
          <div className="dialog__actions">
            <button type="button" className="btn btn--primary" onClick={close}>
              Close
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="dialog__text">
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
    </Dialog>
  )
}
