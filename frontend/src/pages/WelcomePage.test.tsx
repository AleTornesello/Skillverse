import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { renderWithProviders } from '../test/renderWithProviders'
import { WelcomePage } from './WelcomePage'

function stubFetch(response: Promise<Response>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => response),
  )
}

describe('WelcomePage', () => {
  it('renders the welcome heading', () => {
    stubFetch(new Promise(() => undefined))
    renderWithProviders(<WelcomePage />)

    expect(screen.getByRole('heading', { level: 1, name: 'Welcome to Skillverse' })).toBeVisible()
  })

  it('shows a loading state while the API status is being checked', () => {
    stubFetch(new Promise(() => undefined))
    renderWithProviders(<WelcomePage />)

    expect(screen.getByRole('status')).toHaveTextContent('Checking API status…')
  })

  it('shows the API as online when the health check succeeds', async () => {
    stubFetch(Promise.resolve(Response.json({ status: 'ok' })))
    renderWithProviders(<WelcomePage />)

    expect(await screen.findByText('API is online')).toBeVisible()
  })

  it('shows the API as unreachable when the health check fails', async () => {
    stubFetch(
      Promise.resolve(
        Response.json({ error: { code: 'internal', message: 'boom' } }, { status: 500 }),
      ),
    )
    renderWithProviders(<WelcomePage />)

    expect(await screen.findByText('API is unreachable')).toBeVisible()
  })
})
