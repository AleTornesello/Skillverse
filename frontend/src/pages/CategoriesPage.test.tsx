import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MemoryRouter, Route, Routes } from 'react-router'

import { summary } from '../test/fixtures'
import { mockApi, page } from '../test/mockApi'
import { renderRoute, renderWithProviders } from '../test/renderWithProviders'
import { CategoriesPage } from './CategoriesPage'

function CategoriesRoute() {
  return (
    <MemoryRouter initialEntries={['/skills']}>
      <Routes>
        <Route path="/:kind" element={<CategoriesPage />} />
      </Routes>
    </MemoryRouter>
  )
}

describe('CategoriesPage', () => {
  it('lists the categories of the chosen kind with their counts', async () => {
    const requests = mockApi({
      '/api/v1/categories': () =>
        page([
          { slug: 'bug-hunting', name: 'Bug hunting', count: 3 },
          { slug: 'qa', name: 'QA', count: 1 },
        ]),
    })
    renderRoute('/agents')

    const link = await screen.findByRole('link', { name: /Bug hunting\s*3 Agents/ })
    expect(link).toHaveAttribute('href', '/agents/categories/bug-hunting')
    expect(screen.getByRole('link', { name: /QA\s*1 Agent$/ })).toBeVisible()
    const url = requests.find((u) => u.pathname === '/api/v1/categories')
    expect(url?.searchParams.get('kind')).toBe('agent')
  })

  it('filters categories by model family', async () => {
    const requests = mockApi({
      '/api/v1/categories': () => page([{ slug: 'qa', name: 'QA', count: 1 }]),
    })
    renderRoute('/skills')
    await screen.findByRole('link', { name: /QA/ })

    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))
    fireEvent.change(screen.getByLabelText('Made for'), { target: { value: 'deepseek' } })

    expect(await screen.findByRole('link', { name: /QA/ })).toHaveAttribute(
      'href',
      '/skills/categories/qa?model=deepseek',
    )
    const lastUrl = requests.at(-1)
    expect(lastUrl?.searchParams.get('model_family')).toBe('deepseek')
  })

  it('shows an empty state when nothing is indexed', async () => {
    mockApi({ '/api/v1/categories': () => page([]) })
    renderRoute('/skills')

    expect(await screen.findByText('No skills have been indexed yet.')).toBeVisible()
  })

  it('shows an error state when the API fails', async () => {
    mockApi({ '/api/v1/categories': () => new Response(null, { status: 500 }) })
    renderRoute('/skills')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
  })

  it('shows skeleton tiles while loading', () => {
    mockApi({ '/api/v1/categories': () => new Promise(() => undefined) as never })
    const { container } = renderWithProviders(<CategoriesRoute />)

    expect(screen.getByText('Loading categories…')).toBeInTheDocument()
    expect(container.querySelectorAll('.category-tile .skeleton').length).toBeGreaterThan(0)
  })

  it('searches categories and shows the best matches, keeping the search in links', async () => {
    const requests = mockApi({
      '/api/v1/categories': (url) =>
        page(url.searchParams.get('q') ? [{ slug: 'qa', name: 'QA', count: 2 }] : []),
      '/api/v1/agents': () => page([summary()]),
    })
    renderRoute('/agents')
    expect(await screen.findByText('No agents have been indexed yet.')).toBeVisible()

    fireEvent.change(screen.getByLabelText('Search agents'), { target: { value: 'bug' } })

    expect(await screen.findByRole('link', { name: /QA\s*2 matching Agents/ })).toHaveAttribute(
      'href',
      '/agents/categories/qa?q=bug',
    )
    expect(screen.getByRole('heading', { name: 'Best matches' })).toBeVisible()
    expect(await screen.findByRole('link', { name: 'bug-hunter' })).toBeVisible()
    const itemsUrl = requests.find((url) => url.pathname === '/api/v1/agents')
    expect(itemsUrl?.searchParams.get('q')).toBe('bug')
    expect(itemsUrl?.searchParams.get('sort')).toBe('relevance')
  })

  it('keeps advanced filters closed and counts the applied ones on the trigger', async () => {
    const requests = mockApi({
      '/api/v1/categories': () => page([{ slug: 'qa', name: 'QA', count: 1 }]),
    })
    renderRoute('/skills?model=claude&updated=outdated&repo=acme')
    await screen.findByRole('link', { name: /QA/ })

    const trigger = screen.getByRole('button', { name: /Filters/ })
    expect(trigger).toHaveAttribute('aria-expanded', 'false')
    expect(trigger).toHaveTextContent('3 filters applied')
    const panel = screen.getByLabelText('Advanced filters')
    expect(panel).not.toBeVisible()
    const url = requests.find((u) => u.pathname === '/api/v1/categories')
    expect(url?.searchParams.get('model_family')).toBe('claude')
    expect(url?.searchParams.get('repository')).toBe('acme')
    expect(url?.searchParams.get('updated_before')).toMatch(/^\d{4}-\d{2}-\d{2}T00:00:00/)

    fireEvent.click(trigger)

    expect(trigger).toHaveAttribute('aria-expanded', 'true')
    expect(trigger).not.toHaveTextContent('filters applied')
    expect(panel).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.has('model_family')).toBe(false)
    })
  })

  it('offers to clear the search when nothing matches', async () => {
    mockApi({ '/api/v1/categories': () => page([]), '/api/v1/skills': () => page([]) })
    const router = renderRoute('/skills?q=zzz&model=gpt')

    fireEvent.click(await screen.findByRole('button', { name: 'Clear search and filters' }))

    expect(router.state.location.search).toBe('')
  })
})
