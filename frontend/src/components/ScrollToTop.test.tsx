import { act } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

describe('ScrollToTop', () => {
  const scrollTo = vi.fn()

  beforeEach(() => {
    scrollTo.mockClear()
    vi.stubGlobal('scrollTo', scrollTo)
    mockApi({})
  })

  it('scrolls to the top when a link opens another page', async () => {
    const router = renderRoute('/agents')
    scrollTo.mockClear()

    await act(() => router.navigate('/repositories/acme/tools'))

    expect(scrollTo).toHaveBeenCalledWith(0, 0)
  })

  it('keeps the position when only the query string changes', async () => {
    const router = renderRoute('/repositories/acme/tools')
    scrollTo.mockClear()

    await act(() => router.navigate('/repositories/acme/tools?item=a2', { replace: true }))

    expect(scrollTo).not.toHaveBeenCalled()
  })

  it('leaves back navigation to the browser', async () => {
    const router = renderRoute('/agents')
    await act(() => router.navigate('/repositories/acme/tools'))
    scrollTo.mockClear()

    await act(() => router.navigate(-1))

    expect(scrollTo).not.toHaveBeenCalled()
  })
})
