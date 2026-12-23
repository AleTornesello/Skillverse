import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ADA } from '../../pages/LoginPage.test'
import { category, summary } from '../../test/fixtures'
import { mockApi, page } from '../../test/mockApi'
import { renderRoute } from '../../test/renderWithProviders'

function listRequests(requests: URL[]) {
  return requests.filter((url) => url.pathname === '/api/v1/agents')
}

describe('favorites filter', () => {
  it('narrows the list to favorites for signed-in users', async () => {
    const requests = mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/agents': () => page([summary()]),
      '/api/v1/favorites/ids': () => Response.json({ items: [] }),
    })
    const router = renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })
    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))

    fireEvent.click(await screen.findByLabelText('Only my favorites'))

    await waitFor(() => {
      expect(listRequests(requests).at(-1)?.searchParams.get('favorites')).toBe('true')
    })
    expect(router.state.location.search).toBe('?favorites=1')
    expect(screen.getByLabelText('Only my favorites')).toBeChecked()
  })

  it('is not offered to anonymous visitors', async () => {
    mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting')
    await screen.findByRole('link', { name: 'bug-hunter' })

    fireEvent.click(screen.getByRole('button', { name: 'Filters' }))

    expect(screen.getByLabelText('Project stars')).toBeVisible()
    expect(screen.queryByLabelText('Only my favorites')).toBeNull()
  })

  it('is ignored in a shared link opened by an anonymous visitor', async () => {
    const requests = mockApi({ '/api/v1/agents': () => page([summary()]) })
    renderRoute('/agents/categories/bug-hunting?favorites=1')

    expect(await screen.findByRole('link', { name: 'bug-hunter' })).toBeVisible()
    expect(listRequests(requests).at(-1)?.searchParams.has('favorites')).toBe(false)
  })

  it('counts favorites per category on the categories page', async () => {
    const requests = mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/categories': () => page([category('qa', { name: 'QA', count: 1 })]),
      '/api/v1/favorites/ids': () => Response.json({ items: [] }),
    })
    renderRoute('/agents?favorites=1')

    expect(await screen.findByText('1 matching agent')).toBeVisible()
    const categories = requests.filter((url) => url.pathname === '/api/v1/categories')
    expect(categories.at(-1)?.searchParams.get('favorites')).toBe('true')
    expect(screen.getByRole('link', { name: /QA/ })).toHaveAttribute(
      'href',
      '/agents/categories/qa?favorites=1',
    )
  })
})
