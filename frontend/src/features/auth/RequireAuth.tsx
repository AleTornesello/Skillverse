import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useCurrentUser } from '../../api/auth'
import { loginPath } from '../../lib/auth'

/**
 * Guards a user-only route: anonymous visitors go to the sign-in page, which brings them back
 * afterwards. Wrap the route's element: `{ path: '/me', element: <RequireAuth><MePage /></RequireAuth> }`.
 */
export function RequireAuth({ children }: Readonly<{ children: ReactNode }>) {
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
  return <>{children}</>
}
