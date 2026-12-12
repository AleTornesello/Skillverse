import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { OAuthButtons } from './OAuthButtons'

interface AuthCardProps {
  title: string
  intro: string
  next: string
  error?: string | null
  footer: ReactNode
  children: ReactNode
}

/** Layout shared by the sign-in and sign-up pages: social buttons, then the form. */
export function AuthCard({ title, intro, next, error, footer, children }: Readonly<AuthCardProps>) {
  return (
    <main className="page auth-page">
      <section className="auth-card surface" aria-labelledby="auth-title">
        <h1 id="auth-title" className="auth-card__title">
          {title}
        </h1>
        <p className="auth-card__intro">{intro}</p>
        {error && (
          <p className="state--inline state--error" role="alert">
            {error}
          </p>
        )}
        <OAuthButtons next={next} />
        {children}
        <p className="auth-card__legal">
          By continuing you agree to the <Link to="/terms">terms of use</Link> and confirm you have
          read the <Link to="/privacy">privacy policy</Link>.
        </p>
        <p className="auth-card__footer">{footer}</p>
      </section>
    </main>
  )
}
