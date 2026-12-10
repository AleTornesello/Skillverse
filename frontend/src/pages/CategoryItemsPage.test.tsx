import { fireEvent, screen, waitFor, within } from '@testing-library/react'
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

  it('sorts by last update without spreading across repositories', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting?page=2')
    await screen.findByRole('link', { name: 'bug-hunter' })

    fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'updated' } })

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('sort')).toBe('updated')
    })
    const url = requests.at(-1)
    expect(url?.searchParams.has('per_repo')).toBe(false)
    expect(url?.searchParams.get('page')).toBe('1')
  })

  it('searches and filters within the category', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    const router = renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })

    fireEvent.change(screen.getByLabelText('Search Bug hunting agents'), {
      target: { value: 'hunter' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))
    fireEvent.change(screen.getByLabelText('Repository'), { target: { value: 'acme/tools' } })

    await waitFor(() => {
      expect(router.state.location.search).toBe('?q=hunter&repo=acme%2Ftools')
    })
    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('repository')).toBe('acme/tools')
    })
    const url = requests.at(-1)
    expect(url?.searchParams.get('q')).toBe('hunter')
    expect(url?.searchParams.get('category')).toBe('bug-hunting')
    expect(url?.searchParams.get('sort')).toBe('relevance')
    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' })
    expect(within(breadcrumb).getByRole('link', { name: 'Agents' })).toHaveAttribute(
      'href',
      '/agents?q=hunter&repo=acme%2Ftools',
    )
  })

  it('does not apply an invalid repository', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })
    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))

    const input = screen.getByLabelText('Repository')
    fireEvent.change(input, { target: { value: 'not a repo' } })

    expect(input).toHaveAttribute('aria-invalid', 'true')
    await new Promise((resolve) => setTimeout(resolve, 400))
    expect(requests.every((url) => !url.searchParams.has('repository'))).toBe(true)
  })

  it('shows skeleton cards while loading', () => {
    mockApi({ '/api/v1/agents': () => new Promise(() => undefined) as never })
    renderRoute('/agents/categories/bug-hunting')

    expect(screen.getByText('Loading agents…')).toBeInTheDocument()
    expect(document.querySelectorAll('.card .skeleton').length).toBeGreaterThan(0)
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
