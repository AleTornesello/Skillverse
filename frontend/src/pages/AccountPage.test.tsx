import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

describe('AccountPage', () => {
  it('sends anonymous visitors to sign in first', async () => {
    mockApi({
      '/api/v1/auth/me': () =>
        Response.json({ error: { code: 'unauthorized', message: 'x' } }, { status: 401 }),
    })

    const router = renderRoute('/account')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/login')
    })
    expect(router.state.location.search).toBe('?next=%2Faccount')
  })

  it.each([
    ['admin', 1],
    ['user', 0],
  ] as const)('marks only admins with a badge (%s)', async (role, badges) => {
    mockApi({
      '/api/v1/auth/me': () => Response.json({ ...ADA, role }),
      '/api/v1/favorites': () => page([]),
    })

    renderRoute('/account')

    await screen.findByRole('heading', { name: 'Your account' })
    expect(screen.queryAllByText('Admin')).toHaveLength(badges)
  })

  it('deletes the account only after the username is typed', async () => {
    let deleted = false
    mockApi({
      '/api/v1/auth/me': (_url, init) => {
        if (init?.method === 'DELETE') {
          deleted = true
          return new Response(null, { status: 204 })
        }
        return Response.json(ADA)
      },
      '/api/v1/favorites': () => page([]),
    })

    const router = renderRoute('/account')
    const button = await screen.findByRole('button', { name: 'Delete my account' })
    expect(button).toBeDisabled()

    fireEvent.change(screen.getByLabelText('Type ada to confirm'), { target: { value: 'ADA' } })
    expect(button).toBeEnabled()
    fireEvent.click(button)

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(deleted).toBe(true)
    expect(await screen.findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('reports a failed deletion', async () => {
    mockApi({
      '/api/v1/auth/me': (_url, init) =>
        init?.method === 'DELETE' ? new Response('boom', { status: 500 }) : Response.json(ADA),
      '/api/v1/favorites': () => page([]),
    })

    renderRoute('/account')
    fireEvent.change(await screen.findByLabelText('Type ada to confirm'), {
      target: { value: 'ada' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Delete my account' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not delete the account')
  })
})
