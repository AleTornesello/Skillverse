import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { FavoriteRead } from '../../api/favorites'
import { ADA } from '../../pages/LoginPage.test'
import { summary, workflowDetail } from '../../test/fixtures'
import { mockApi, page } from '../../test/mockApi'
import { renderRoute } from '../../test/renderWithProviders'

function favorite(item: FavoriteRead['item']): FavoriteRead {
  return { kind: item.kind, created_at: '2026-12-10T00:00:00Z', item }
}

const favorites = [favorite(workflowDetail()), favorite(summary())]

describe('FavoritesList', () => {
  it('lists the favorites on the account page, newest first', async () => {
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/favorites': () => page(favorites),
      '/api/v1/favorites/ids': () =>
        Response.json({
          items: [
            { kind: 'workflow', item_id: 'w1' },
            { kind: 'agent', item_id: 'a1' },
          ],
        }),
    })

    renderRoute('/account')

    expect(await screen.findByRole('heading', { name: 'Favorites' })).toBeVisible()
    const links = await screen.findAllByRole('link', { name: /Issue Triage|bug-hunter/ })
    expect(links.map((link) => link.textContent)).toEqual(['Issue Triage', 'bug-hunter'])
    expect(
      await screen.findByRole('button', { name: 'Remove bug-hunter from favorites' }),
    ).toBeVisible()
  })

  it('shows only the favorites of the chosen kind', async () => {
    const requests = mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/favorites': () => page([]),
      '/api/v1/favorites/ids': () => Response.json({ items: [] }),
    })

    renderRoute('/account')
    expect(
      await screen.findByText(
        'No favorites yet. Use the heart on a skill, agent or workflow to save it here.',
      ),
    ).toBeVisible()

    fireEvent.change(screen.getByLabelText('Show'), { target: { value: 'skill' } })

    expect(await screen.findByText('No favorite skills yet.')).toBeVisible()
    const listed = requests.filter((url) => url.pathname === '/api/v1/favorites')
    expect(listed.at(-1)?.searchParams.get('kind')).toBe('skill')
    expect(listed[0]?.searchParams.has('kind')).toBe(false)
  })

  it('reports a list that failed to load', async () => {
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/favorites': () => new Response(null, { status: 500 }),
    })

    renderRoute('/account')

    await waitFor(() => {
      expect(screen.getAllByRole('alert')[0]).toHaveTextContent('Something went wrong')
    })
  })
})
