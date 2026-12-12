import { useEffect, useId, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router'

import { MAIN_NAV } from '../lib/navigation'

/**
 * The main sections as a drop-down menu, for screens too narrow to list them in the top bar.
 * Closes when a section is picked, on Escape or on a click outside.
 */
export function MobileNav() {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const root = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const { pathname } = useLocation()

  useEffect(() => {
    if (!open) return undefined
    function onPointerDown(event: PointerEvent) {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false)
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  const current = MAIN_NAV.find((link) => pathname.startsWith(link.to))

  return (
    <div className="mobile-nav" ref={root}>
      <button
        ref={button}
        type="button"
        className="mobile-nav__button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => {
          setOpen((value) => !value)
        }}
      >
        <span>{current?.label ?? 'Browse'}</span>
        <svg
          className="mobile-nav__chevron"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M4 6l4 4 4-4" />
        </svg>
      </button>
      <nav id={panelId} aria-label="Main" className="mobile-nav__panel surface" hidden={!open}>
        <ul>
          {MAIN_NAV.map((link) => (
            <li key={link.to}>
              <NavLink
                to={link.to}
                onClick={() => {
                  setOpen(false)
                }}
              >
                {link.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
