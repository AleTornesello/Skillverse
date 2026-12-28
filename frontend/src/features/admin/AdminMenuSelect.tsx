import { useId } from 'react'
import { useLocation, useNavigate } from 'react-router'

import type { AdminSection } from '../../lib/admin'

/** The admin page's menu as a dropdown, for narrow screens. Picking a section opens it. */
export function AdminMenuSelect({ sections }: Readonly<{ sections: AdminSection[] }>) {
  const id = useId()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const current = sections.find(({ to }) => pathname.startsWith(to))

  return (
    <div className="admin-select">
      <label htmlFor={id} className="visually-hidden">
        Admin section
      </label>
      <select
        id={id}
        className="select"
        value={current?.to ?? ''}
        onChange={(event) => {
          void navigate(event.target.value)
        }}
      >
        {/* Shown only at the address of a section the user may not open. */}
        {!current && (
          <option value="" disabled>
            Choose a section
          </option>
        )}
        {sections.map(({ to, label }) => (
          <option key={to} value={to}>
            {label}
          </option>
        ))}
      </select>
    </div>
  )
}
