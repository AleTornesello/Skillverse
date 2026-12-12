import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ADA } from '../../pages/LoginPage.test'
import { mockApi } from '../../test/mockApi'
import { renderRoute } from '../../test/renderWithProviders'

describe('UserMenu', () => {
  it('invites anonymous visitors to sign in, coming back to the same page', async () => {
    mockApi({
      '/api/v1/auth/me': () =>
        Response.json({ error: { code: 'unauthorized', message: 'x' } }, { status: 401 }),
    })

    renderRoute('/stats')

    expect(await screen.findByRole('link', { name: 'Sign in' })).toHaveAttribute(
      'href',
      '/login?next=%2Fstats',
    )
  })

  it('shows the signed-in user and signs out', async () => {
    let signedOut = false
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/auth/logout': () => {
        signedOut = true
        return new Response(null, { status: 204 })
      },
    })

    renderRoute('/stats')
    fireEvent.click(await screen.findByLabelText('Account: ada'))
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))

    expect(await screen.findByRole('link', { name: 'Sign in' })).toBeInTheDocument()
    await waitFor(() => {
      expect(signedOut).toBe(true)
    })
  })
})
