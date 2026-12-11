import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderWithProviders } from '../test/renderWithProviders'
import { LastScan } from './LastScan'

const NOW = new Date('2026-12-11T12:00:00Z')

describe('LastScan', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(NOW)
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('shows how long ago the last scan finished', async () => {
    mockApi({
      '/api/v1/index-jobs/latest': () =>
        Response.json({
          status: 'partial',
          started_at: '2026-12-11T08:55:00Z',
          finished_at: '2026-12-11T09:00:00Z',
        }),
    })
    renderWithProviders(<LastScan />)

    const time = await screen.findByText('3 hours ago')
    expect(time.tagName).toBe('TIME')
    expect(time).toHaveAttribute('dateTime', '2026-12-11T09:00:00Z')
    expect(time.closest('p')).toHaveTextContent('Last scan 3 hours ago')
  })

  it('shows nothing before the first scan', async () => {
    const requested = mockApi({})
    const { container } = renderWithProviders(<LastScan />)

    await vi.waitFor(() => {
      expect(requested).toHaveLength(1)
    })
    expect(container).toBeEmptyDOMElement()
  })
})
