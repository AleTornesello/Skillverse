import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'

import { mockApi } from '../../test/mockApi'

import { useBrowseFilters } from './useBrowseFilters'

/** Renders the hook on a bare route and hands back its latest result and the router. */
function renderBrowseFilters(url: string) {
  const result: { current?: ReturnType<typeof useBrowseFilters> } = {}
  function Probe() {
    result.current = useBrowseFilters()
    return null
  }
  const router = createMemoryRouter([{ path: '/agents', element: <Probe /> }], {
    initialEntries: [url],
  })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  const hook = () => {
    if (!result.current) throw new Error('hook not rendered')
    return result.current
  }
  return { hook, router }
}

describe('useBrowseFilters', () => {
  beforeEach(() => {
    mockApi({})
  })

  it('reads the filters and page from the URL', () => {
    const { hook } = renderBrowseFilters('/agents?q=lint&page=3')

    expect(hook().filters.q).toBe('lint')
    expect(hook().page).toBe(3)
  })

  it('keeps both of two updates made in a row, back on the first page', () => {
    const { hook, router } = renderBrowseFilters('/agents?page=2')

    act(() => {
      hook().update({ q: 'lint' })
      hook().update({ model: 'claude' })
    })

    expect(router.state.location.search).toBe('?q=lint&model=claude')
  })

  it('builds on a URL changed by navigation', async () => {
    const { hook, router } = renderBrowseFilters('/agents')

    await act(() => router.navigate('/agents?q=lint'))
    act(() => {
      hook().update({ model: 'claude' })
    })
    expect(router.state.location.search).toBe('?q=lint&model=claude')

    await act(() => router.navigate('/agents?q=docs'))
    act(() => {
      hook().setPage(2)
    })
    expect(router.state.location.search).toBe('?q=docs&page=2')
  })

  it('clears every filter', () => {
    const { hook, router } = renderBrowseFilters('/agents?q=lint&model=claude&page=2')

    act(() => {
      hook().clearAll()
    })

    expect(router.state.location.search).toBe('')
  })
})
