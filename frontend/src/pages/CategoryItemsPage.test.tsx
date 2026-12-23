import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi, page } from '../test/mockApi'
import { category, summary, testingCategory, workflowDetail } from '../test/fixtures'
import { renderRoute } from '../test/renderWithProviders'

describe('CategoryItemsPage', () => {
  it('lists the items of the category, linking to their project page', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')

    const link = await screen.findByRole('link', { name: 'bug-hunter' })
    expect(link).toHaveAttribute('href', '/repositories/acme/tools?kind=agent&item=a1')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Bug hunting agents')
    expect(screen.getByText('Claude Code · sonnet')).toBeVisible()
    const url = requests.find((u) => u.pathname === '/api/v1/agents')
    expect(url?.searchParams.get('category')).toBe('bug-hunting')
  })

  it('lists agentic workflows with what starts them', async () => {
    const requests = mockApi({ '/api/v1/workflows': () => page([workflowDetail()]) })
    renderRoute('/workflows/categories/issue-triage')

    const link = await screen.findByRole('link', { name: 'Issue Triage' })
    expect(link).toHaveAttribute('href', '/repositories/acme/tools?kind=workflow&item=w1')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Issue triage agentic workflows',
    )
    const card = link.closest('article')
    expect(card).not.toBeNull()
    expect(within(card as HTMLElement).getByText('issues')).toBeVisible()
    expect(within(card as HTMLElement).getByText('GitHub Agentic Workflows')).toBeVisible()
    expect(requests.some((u) => u.pathname === '/api/v1/workflows')).toBe(true)
  })

  it('lists in plain order until the per-project limit is turned on', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    const router = renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })
    const first = requests.find((url) => url.pathname === '/api/v1/agents')
    expect(first?.searchParams.has('per_repo')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))
    expect(screen.queryByLabelText('Max per project')).toBeNull()

    fireEvent.click(screen.getByLabelText('Limit items per project'))

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('per_repo')).toBe('3')
    })
    fireEvent.change(screen.getByLabelText('Max per project'), { target: { value: '5' } })
    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('per_repo')).toBe('5')
    })
    expect(router.state.location.search).toBe('?per_repo=5')

    fireEvent.click(screen.getByLabelText('Limit items per project'))
    await waitFor(() => {
      expect(router.state.location.search).toBe('')
    })
    expect(screen.queryByLabelText('Max per project')).toBeNull()
  })

  it('ignores an out-of-range per-project limit', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting?per_repo=2')
    await screen.findByRole('link', { name: 'bug-hunter' })
    fireEvent.click(screen.getByRole('button', { name: /Filters/ }))

    const input = screen.getByLabelText('Max per project')
    fireEvent.change(input, { target: { value: '0' } })

    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(requests.at(-1)?.searchParams.get('per_repo')).toBe('2')
  })

  it('filters by project stars', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })
    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))

    fireEvent.change(screen.getByLabelText('Project stars'), { target: { value: '100' } })

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('min_stars')).toBe('100')
    })
  })

  it('counts the stars filter and the per-project limit on the filters badge', async () => {
    mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting?stars=250&per_repo=3')
    await screen.findByRole('link', { name: 'bug-hunter' })

    const trigger = screen.getByRole('button', { name: /Filters/ })
    expect(trigger).toHaveTextContent('2 filters applied')
    fireEvent.click(trigger)
    // A star count that isn't a preset is still offered, so the select shows the real filter.
    expect(screen.getByLabelText('Project stars')).toHaveValue('250')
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

  it('sorts by popularity by default and offers both directions', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    const router = renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })

    const first = requests.find((url) => url.pathname === '/api/v1/agents')
    expect(first?.searchParams.get('sort')).toBe('stars_desc')
    const select = screen.getByLabelText('Sort by')
    expect(select).toHaveDisplayValue('Most popular')

    fireEvent.change(select, { target: { value: 'stars_asc' } })

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('sort')).toBe('stars_asc')
    })
    expect(router.state.location.search).toBe('?sort=stars_asc')
    fireEvent.change(select, { target: { value: 'stars_desc' } })
    // The default order is not written to the URL.
    await waitFor(() => {
      expect(router.state.location.search).toBe('')
    })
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
    mockApi({})
    const router = renderRoute('/widgets/categories/qa')

    expect(await screen.findByRole('heading', { name: 'Welcome to Skillverse' })).toBeVisible()
    expect(router.state.location.pathname).toBe('/')
  })

  it('narrows the list to a sub-category, keeping the filters', async () => {
    const requests = mockApi({
      '/api/v1/agents': () => page([summary()]),
      '/api/v1/categories': () => page([testingCategory()]),
    })
    const router = renderRoute('/agents/categories/testing?model=claude&page=2')
    const nav = await screen.findByRole('navigation', { name: 'Sub-categories' })
    expect(within(nav).getByRole('link', { name: 'All 6' })).toHaveAttribute('aria-current', 'true')

    fireEvent.click(within(nav).getByRole('link', { name: 'Unit tests & TDD 3' }))

    await waitFor(() => {
      expect(router.state.location.search).toBe('?sub=unit-tests-tdd&model=claude')
    })
    await waitFor(() => {
      const url = requests.findLast((u) => u.pathname === '/api/v1/agents')
      expect(url?.searchParams.get('subcategory')).toBe('unit-tests-tdd')
      expect(url?.searchParams.get('category')).toBe('testing')
      expect(url?.searchParams.get('page')).toBe('1')
    })
    expect(within(nav).getByRole('link', { name: 'Unit tests & TDD 3' })).toHaveAttribute(
      'aria-current',
      'true',
    )
    expect(within(nav).getByRole('link', { name: 'All 6' })).not.toHaveAttribute('aria-current')
    // The sub-category is not one of the advanced filters, and other categories don't have it.
    expect(screen.getByRole('button', { name: /Filters/ })).toHaveTextContent('1 filter applied')
    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' })
    expect(within(breadcrumb).getByRole('link', { name: 'Agents' })).toHaveAttribute(
      'href',
      '/agents?model=claude',
    )
    const counts = requests.filter((u) => u.pathname === '/api/v1/categories')
    expect(counts.every((u) => !u.searchParams.has('subcategory'))).toBe(true)
  })

  it('shows no sub-categories where the category is not divided', async () => {
    mockApi({
      '/api/v1/agents': () => page([summary()]),
      '/api/v1/categories': () => page([category('games', { name: 'Games' })]),
    })
    renderRoute('/agents/categories/games')

    await screen.findByRole('link', { name: 'bug-hunter' })
    expect(screen.queryByRole('navigation', { name: 'Sub-categories' })).toBeNull()
  })
})
