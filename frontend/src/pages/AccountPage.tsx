import { useNavigate } from 'react-router'

import { useCurrentUser } from '../api/auth'
import { DeleteAccount } from '../features/account/DeleteAccount'
import { ACCOUNT_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

/** The signed-in user's private profile. Rendered behind `RequireAuth`. */
export function AccountPage() {
  usePageMeta(ACCOUNT_META)
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  if (!user) return null

  return (
    <main className="page account-page">
      <div className="page__header">
        <h1>Your account</h1>
      </div>
      <p className="account-page__who">
        Signed in as <strong>{user.username}</strong>
        {user.providers.length > 0 && <> through {user.providers.join(', ')}</>}.
      </p>
      <DeleteAccount
        user={user}
        onDeleted={() => {
          void navigate('/', { replace: true })
        }}
      />
    </main>
  )
}
