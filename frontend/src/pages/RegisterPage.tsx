import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'

import { useCurrentUser } from '../api/auth'
import { AuthCard } from '../features/auth/AuthCard'
import { RegisterForm } from '../features/auth/RegisterForm'
import { safeNextPath } from '../lib/auth'
import { REGISTER_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

export function RegisterPage() {
  usePageMeta(REGISTER_META)
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const next = safeNextPath(params.get('next'))
  const loginPath = next === '/' ? '/login' : `/login?${new URLSearchParams({ next })}`

  if (user) return <Navigate to={next} replace />

  return (
    <AuthCard
      title="Create an account"
      intro="Pick a username and password, or continue with an account you already have."
      next={next}
      footer={
        <>
          Already have an account? <Link to={loginPath}>Sign in</Link>
        </>
      }
    >
      <RegisterForm
        onSignedIn={() => {
          void navigate(next, { replace: true })
        }}
      />
    </AuthCard>
  )
}
