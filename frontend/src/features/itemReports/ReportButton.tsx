import { useState } from 'react'

import type { ItemKind } from '../../api/catalog'
import { ReportDialog } from './ReportDialog'

interface ReportButtonProps {
  kind: ItemKind
  id: string
  /** The item's name, so the dialog says what is being reported. */
  name: string
}

/** Opens the form to report a problem with an item. */
export function ReportButton(props: Readonly<ReportButtonProps>) {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <>
      <button
        type="button"
        className="report-button"
        aria-haspopup="dialog"
        onClick={() => {
          setIsOpen(true)
        }}
      >
        <svg
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M3.5 14V2.5M3.5 3h8.25L10 6l1.75 3H3.5" />
        </svg>
        Report
      </button>
      {isOpen && (
        <ReportDialog
          {...props}
          onClose={() => {
            setIsOpen(false)
          }}
        />
      )}
    </>
  )
}
