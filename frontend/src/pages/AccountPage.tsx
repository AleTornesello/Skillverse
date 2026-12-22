import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router'

import { useCurrentUser, useSignedOut } from '../api/auth'
import { DeleteAccount } from '../features/account/DeleteAccount'
import { FavoritesList } from '../features/account/FavoritesList'
import { ACCOUNT_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

/** The signed-in user's private profile. Rendered behind `RequireAuth`. */
export function AccountPage() {
  usePageMeta(ACCOUNT_META)
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const signedOut = useSignedOut()
  const deleted = useRef(false)

  // Forget the user only once this guarded page is gone, or its guard would send the visitor
  // to the sign-in page instead. Clearing right after `navigate()` raced with the route change.
  useEffect(
    () => () => {
      if (deleted.current) signedOut()
    },
    [signedOut],
  )

  if (!user) return null

  return (
    <main className="page account-page">
      <div className="page__header">
        <h1>Your account</h1>
      </div>
      <p className="account-page__who">
        Signed in as <strong>{user.username}</strong>
        {user.providers.length > 0 && <> through {user.providers.join(', ')}</>}.
        {user.role === 'admin' && <span className="badge account-page__role">Admin</span>}
      </p>
      <FavoritesList />
      <DeleteAccount
        user={user}
        onDeleted={() => {
          deleted.current = true
          void navigate('/', { replace: true })
        }}
      />
    </main>
  )
}
