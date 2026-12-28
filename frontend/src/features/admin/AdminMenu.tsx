import { NavLink } from 'react-router'

import type { AdminSection } from '../../lib/admin'

/** The admin page's menu, on the left. Narrow screens show `AdminMenuSelect` instead. */
export function AdminMenu({ sections }: Readonly<{ sections: AdminSection[] }>) {
  return (
    <nav className="admin-menu" aria-label="Admin">
      <ul>
        {sections.map(({ to, label, iconPath }) => (
          <li key={to}>
            <NavLink to={to}>
              <svg
                viewBox="0 0 16 16"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.5}
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d={iconPath} />
              </svg>
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
