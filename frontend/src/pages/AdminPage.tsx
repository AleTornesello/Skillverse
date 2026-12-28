import { Navigate, Outlet, useMatch } from 'react-router'

import { useCurrentUser } from '../api/auth'
import { AdminMenu } from '../features/admin/AdminMenu'
import { AdminMenuSelect } from '../features/admin/AdminMenuSelect'
import { adminSections } from '../lib/admin'

/**
 * The admin area: a menu of its sections and, next to it, the open one (a child route). `/admin`
 * opens the first section. Rendered behind `RequireAuth`; each section checks its own permission.
 */
export function AdminPage() {
  const { data: user } = useCurrentUser()
  const isIndex = useMatch('/admin') !== null
  const sections = adminSections(user)
  const [first] = sections

  if (!first) {
    return (
      <p className="state state--error" role="alert">
        Your account does not have access to this page.
      </p>
    )
  }
  if (isIndex) return <Navigate to={first.to} replace />

  return (
    <main className="page">
      <div className="page__header">
        <h1>Admin</h1>
      </div>
      <div className="admin">
        <AdminMenu sections={sections} />
        <AdminMenuSelect sections={sections} />
        <div className="admin__content">
          <Outlet />
        </div>
      </div>
    </main>
  )
}
