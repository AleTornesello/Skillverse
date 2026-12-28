import { useRef } from 'react'
import { Link, useLocation } from 'react-router'

import { useCurrentUser, useLogout } from '../../api/auth'
import { loginPath } from '../../lib/auth'

/** "Sign in" for anonymous visitors; the user's name and a sign-out button once signed in. */
export function UserMenu() {
  const location = useLocation()
  const { data: user, isPending } = useCurrentUser()
  const logout = useLogout()
  const menu = useRef<HTMLDetailsElement>(null)

  if (isPending) return null
  if (!user) {
    const here = `${location.pathname}${location.search}`
    if (location.pathname === '/login' || location.pathname === '/register') return null
    return (
      <Link to={loginPath(here)} className="btn btn--ghost user-menu__sign-in" aria-label="Sign in">
        <svg
          className="user-menu__sign-in-icon"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          aria-hidden="true"
        >
          <circle cx="8" cy="5.5" r="2.75" />
          <path d="M2.75 14c.6-2.6 2.7-4.25 5.25-4.25s4.65 1.65 5.25 4.25" />
        </svg>
        <span className="user-menu__sign-in-label">Sign in</span>
      </Link>
    )
  }

  const name = user.display_name ?? user.username
  return (
    <details className="user-menu" ref={menu}>
      <summary className="user-menu__trigger" aria-label={`Account: ${user.username}`}>
        {user.avatar_url ? (
          <img
            className="user-menu__avatar"
            src={user.avatar_url}
            alt=""
            referrerPolicy="no-referrer"
          />
        ) : (
          <span className="user-menu__avatar user-menu__avatar--initial" aria-hidden="true">
            {user.username.charAt(0).toUpperCase()}
          </span>
        )}
        <span className="user-menu__name">{user.username}</span>
      </summary>
      <div className="user-menu__panel surface">
        <p className="user-menu__who">
          Signed in as <strong>{name}</strong>
          {name !== user.username && <span className="user-menu__handle">@{user.username}</span>}
        </p>
        <Link
          to="/account"
          className="btn btn--ghost user-menu__item"
          onClick={() => {
            menu.current?.removeAttribute('open')
          }}
        >
          Your account
        </Link>
        {user.permissions.includes('index-jobs:read') && (
          <Link
            to="/admin/index-jobs"
            className="btn btn--ghost user-menu__item"
            onClick={() => {
              menu.current?.removeAttribute('open')
            }}
          >
            Index jobs
          </Link>
        )}
        {user.permissions.includes('reports:manage') && (
          <Link
            to="/admin/reports"
            className="btn btn--ghost user-menu__item"
            onClick={() => {
              menu.current?.removeAttribute('open')
            }}
          >
            Reports
          </Link>
        )}
        <button
          type="button"
          className="btn btn--ghost user-menu__item"
          disabled={logout.isPending}
          onClick={() => {
            logout.mutate(undefined, {
              onSuccess: () => {
                menu.current?.removeAttribute('open')
              },
            })
          }}
        >
          Sign out
        </button>
        {logout.isError && (
          <p className="state--inline state--error" role="alert">
            Could not sign out. Please try again.
          </p>
        )}
      </div>
    </details>
  )
}
