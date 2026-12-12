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
      '/api/v1/categories': () => Response.json({ items: [], total: 0, page: 1, page_size: 100 }),
    })
    const router = renderRoute('/')

    const main = screen.getByRole('main')
    fireEvent.click(within(main).getByRole('link', { name: /^Skills/ }))

    expect(router.state.location.pathname).toBe('/skills')
  })

  it('offers agentic workflows next to agents and skills', () => {
    mockApi({
      '/api/v1/categories': () => Response.json({ items: [], total: 0, page: 1, page_size: 100 }),
    })
    const router = renderRoute('/')

    const main = screen.getByRole('main')
    fireEvent.click(within(main).getByRole('link', { name: /^Workflows/ }))

    expect(router.state.location.pathname).toBe('/workflows')
    expect(screen.getByRole('link', { name: 'Workflows' })).toHaveAttribute('href', '/workflows')
  })

  it('links quietly to the platform stats', () => {
    stubFetch(new Promise(() => undefined))
    const router = renderRoute('/')

    const link = within(screen.getByRole('main')).getByRole('link', {
      name: 'See the platform stats',
    })
    expect(link).not.toHaveClass('btn')
    fireEvent.click(link)

    expect(router.state.location.pathname).toBe('/stats')
  })

  it('credits the author in the footer', () => {
    stubFetch(new Promise(() => undefined))
    renderRoute('/')

    const footer = screen.getByRole('contentinfo')
    expect(within(footer).getByRole('img', { name: 'love' })).toBeInTheDocument()
    expect(within(footer).getByRole('link', { name: 'Alessandro Tornesello' })).toHaveAttribute(
      'href',
      'https://github.com/AleTornesello',
    )
  })
})
