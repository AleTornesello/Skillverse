import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import { ADA } from '../../pages/LoginPage.test'
import { mockApi } from '../../test/mockApi'
import { RequireAuth } from './RequireAuth'

function renderGuarded(url: string) {
  const router = createMemoryRouter(
    [
      {
        path: '/private',
        element: (
          <RequireAuth>
            <p>Secret page</p>
          </RequireAuth>
        ),
      },
      { path: '/login', element: <p>Login page</p> },
    ],
    { initialEntries: [url] },
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

describe('RequireAuth', () => {
  it('sends anonymous visitors to sign in, then back', async () => {
    mockApi({
      '/api/v1/auth/me': () =>
        Response.json({ error: { code: 'unauthorized', message: 'x' } }, { status: 401 }),
    })

    const router = renderGuarded('/private?tab=1')

    expect(await screen.findByText('Login page')).toBeInTheDocument()
    await waitFor(() => {
      expect(router.state.location.search).toBe('?next=%2Fprivate%3Ftab%3D1')
    })
  })

  it('shows the page to signed-in users', async () => {
    mockApi({ '/api/v1/auth/me': () => Response.json(ADA) })

    renderGuarded('/private')

    expect(await screen.findByText('Secret page')).toBeInTheDocument()
  })

  it('reports a failed account check', async () => {
    mockApi({ '/api/v1/auth/me': () => new Response('boom', { status: 500 }) })

    renderGuarded('/private')

    expect(await screen.findByRole('alert')).toHaveTextContent('checking your account')
  })
})
