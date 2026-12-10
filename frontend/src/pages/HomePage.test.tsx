import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

function stubFetch(response: Promise<Response>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => response),
  )
}

describe('HomePage', () => {
  it('renders the welcome heading', () => {
    stubFetch(new Promise(() => undefined))
    renderRoute('/')

    expect(screen.getByRole('heading', { level: 1, name: 'Welcome to Skillverse' })).toBeVisible()
  })

  it('lets the user choose between agents and skills', () => {
    mockApi({
      '/api/v1/health': () => Response.json({ status: 'ok' }),
      '/api/v1/categories': () => Response.json({ items: [], total: 0, page: 1, page_size: 100 }),
    })
    const router = renderRoute('/')

    const main = screen.getByRole('main')
    fireEvent.click(within(main).getByRole('link', { name: /^Skills/ }))

    expect(router.state.location.pathname).toBe('/skills')
  })

  it('shows a loading state while the API status is being checked', () => {
    stubFetch(new Promise(() => undefined))
    renderRoute('/')

    expect(screen.getByRole('status')).toHaveTextContent('Checking API status…')
  })

  it('shows the API as online when the health check succeeds', async () => {
    stubFetch(Promise.resolve(Response.json({ status: 'ok' })))
    renderRoute('/')

    expect(await screen.findByText('API is online')).toBeVisible()
  })

  it('shows the API as unreachable when the health check fails', async () => {
    stubFetch(
      Promise.resolve(
        Response.json({ error: { code: 'internal', message: 'boom' } }, { status: 500 }),
      ),
    )
    renderRoute('/')

    expect(await screen.findByText('API is unreachable')).toBeVisible()
  })
})
