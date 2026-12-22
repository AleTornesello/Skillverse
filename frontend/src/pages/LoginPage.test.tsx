import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { UserRead } from '../api/auth'
import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

export const ADA: UserRead = {
  id: 'u1',
  username: 'ada',
  display_name: null,
  avatar_url: null,
  has_password: true,
  providers: [],
  role: 'user',
  permissions: ['account:delete', 'favorites:manage'],
  created_at: '2026-12-01T00:00:00Z',
}

const anonymous = () =>
  Response.json({ error: { code: 'unauthorized', message: 'Sign in' } }, { status: 401 })

const google = () =>
  Response.json({
    items: [
      { name: 'google', label: 'Google', authorize_url: '/api/v1/auth/oauth/google/authorize' },
    ],
  })

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

describe('LoginPage', () => {
  it('offers the configured social providers, coming back to the page asked for', async () => {
    mockApi({ '/api/v1/auth/me': anonymous, '/api/v1/auth/providers': google })

    renderRoute('/login?next=/skills')

    const link = await screen.findByRole('link', { name: 'Continue with Google' })
    expect(link).toHaveAttribute('href', '/api/v1/auth/oauth/google/authorize?next=%2Fskills')
    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute(
      'href',
      '/register?next=%2Fskills',
    )
  })

  it('works without any social provider', async () => {
    mockApi({
      '/api/v1/auth/me': anonymous,
      '/api/v1/auth/providers': () => Response.json({ items: [] }),
    })

    renderRoute('/login')

    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
    expect(screen.queryByText('or')).not.toBeInTheDocument()
  })

  it('signs in and returns to the next page', async () => {
    let sent: unknown = null
    mockApi({
      '/api/v1/auth/me': anonymous,
      '/api/v1/auth/login': (_url, init) => {
        sent = JSON.parse(init?.body as string)
        return Response.json(ADA)
      },
    })

    const router = renderRoute('/login?next=/stats')
    fill('Username', 'ada')
    fill('Password', 'a-long-password')
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/stats')
    })
    expect(sent).toEqual({ username: 'ada', password: 'a-long-password' })
    expect(await screen.findByRole('group', { name: 'Theme' })).toBeInTheDocument()
    expect(screen.getByLabelText('Account: ada')).toBeInTheDocument()
  })

  it('explains wrong credentials', async () => {
    mockApi({
      '/api/v1/auth/me': anonymous,
      '/api/v1/auth/login': () =>
        Response.json(
          { error: { code: 'invalid_credentials', message: 'Wrong username or password' } },
          { status: 401 },
        ),
    })

    renderRoute('/login')
    fill('Username', 'ada')
    fill('Password', 'nope-nope')
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong username or password.')
  })

  it('shows why a social sign-in failed', async () => {
    mockApi({ '/api/v1/auth/me': anonymous })

    renderRoute('/login?error=oauth_cancelled')

    expect(await screen.findByRole('alert')).toHaveTextContent('Sign-in was cancelled.')
  })

  it('sends signed-in users on', async () => {
    mockApi({ '/api/v1/auth/me': () => Response.json(ADA) })

    const router = renderRoute('/login?next=/stats')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/stats')
    })
  })
})
