import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi, page } from '../test/mockApi'
import { summary } from '../test/fixtures'
import { renderRoute } from '../test/renderWithProviders'

describe('CategoryItemsPage', () => {
  it('lists the items of the category, linking to their project page', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')

    const link = await screen.findByRole('link', { name: 'bug-hunter' })
    expect(link).toHaveAttribute('href', '/repositories/acme/tools?kind=agent&item=a1')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Bug hunting agents')
    expect(screen.getByText('Claude · sonnet')).toBeVisible()
    expect(screen.getByText('Claude Code')).toBeVisible()
    const url = requests[0]
    expect(url?.searchParams.get('category')).toBe('bug-hunting')
  })

  it('asks for results spread across repositories', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')

    await screen.findByRole('link', { name: 'bug-hunter' })
    expect(requests[0]?.searchParams.get('per_repo')).toBe('2')
  })

  it('pages through the results', async () => {
    const requests = mockApi({
      '/api/v1/agents': (url) =>
        Response.json({
          items: [summary({ id: `p${url.searchParams.get('page') ?? '1'}` })],
          total: 30,
          page: Number(url.searchParams.get('page')),
          page_size: 24,
        }),
    })
    renderRoute('/agents/categories/bug-hunting')

    fireEvent.click(await screen.findByRole('button', { name: 'Next' }))

    expect(await screen.findByText('Page 2 of 2')).toBeVisible()
    const lastUrl = requests.at(-1)
    expect(lastUrl?.searchParams.get('page')).toBe('2')
  })

  it('shows an empty state', async () => {
    mockApi({ '/api/v1/skills': () => page([]) })
    renderRoute('/skills/categories/qa')

    expect(await screen.findByText('No skills in this category.')).toBeVisible()
  })

  it('sends unknown kinds back home', async () => {
    mockApi({ '/api/v1/health': () => Response.json({ status: 'ok' }) })
    const router = renderRoute('/widgets/categories/qa')

    expect(await screen.findByRole('heading', { name: 'Welcome to Skillverse' })).toBeVisible()
    expect(router.state.location.pathname).toBe('/')
  })
})
