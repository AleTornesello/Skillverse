import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'

import { useCurrentUser } from '../api/auth'
import { AuthCard } from '../features/auth/AuthCard'
import { LoginForm } from '../features/auth/LoginForm'
import { safeNextPath, signInErrorMessage } from '../lib/auth'
import { LOGIN_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

export function LoginPage() {
  usePageMeta(LOGIN_META)
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const next = safeNextPath(params.get('next'))
  const registerPath = next === '/' ? '/register' : `/register?${new URLSearchParams({ next })}`

  if (user) return <Navigate to={next} replace />

  return (
    <AuthCard
      title="Sign in"
      intro="Browsing never needs an account. Sign in to use the features that do."
      next={next}
      error={signInErrorMessage(params.get('error'))}
      footer={
        <>
          New to Skillverse? <Link to={registerPath}>Create an account</Link>
        </>
      }
    >
      <LoginForm
        onSignedIn={() => {
          void navigate(next, { replace: true })
        }}
      />
    </AuthCard>
  )
}
