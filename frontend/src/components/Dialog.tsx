import { type ReactNode, type RefObject, useEffect, useId } from 'react'

interface DialogProps {
  /** Close it with `ref.current.close()`: unlike removing it, that gives the focus back. */
  ref: RefObject<HTMLDialogElement | null>
  title: string
  /** Called once it has closed, also with Escape. Stop rendering it then. */
  onClose: () => void
  children: ReactNode
}

/** A modal, open as soon as it is rendered. Escape closes it. */
export function Dialog({ ref, title, onClose, children }: Readonly<DialogProps>) {
  const titleId = useId()

  useEffect(() => {
    // Already open when React runs the effect twice in development.
    if (!ref.current?.open) ref.current?.showModal()
  }, [ref])

  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId} onClose={onClose}>
      <h2 id={titleId} className="dialog__title">
        {title}
      </h2>
      {children}
    </dialog>
  )
}
