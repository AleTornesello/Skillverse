import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { type Permission, useCurrentUser } from '../../api/auth'
import { loginPath } from '../../lib/auth'

/**
 * Guards a user-only route: anonymous visitors go to the sign-in page, which brings them back
 * afterwards. Wrap the route's element: `{ path: '/me', element: <RequireAuth><MePage /></RequireAuth> }`.
 * With `permission`, users whose role does not grant it get a message instead of the page.
 */
export function RequireAuth({
  permission,
  children,
}: Readonly<{ permission?: Permission; children: ReactNode }>) {
  const location = useLocation()
  const { data: user, isPending, isError } = useCurrentUser()

  if (isPending) return <output className="state">Loading…</output>
  if (isError) {
    return (
      <p className="state state--error" role="alert">
        Something went wrong while checking your account. Please try again.
      </p>
    )
  }
  if (!user) return <Navigate to={loginPath(`${location.pathname}${location.search}`)} replace />
  if (permission && !user.permissions.includes(permission)) {
    return (
      <p className="state state--error" role="alert">
        Your account does not have access to this page.
      </p>
    )
  }
  return <>{children}</>
}
