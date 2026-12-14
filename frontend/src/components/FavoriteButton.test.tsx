import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ADA } from '../pages/LoginPage.test'
import { detail, repository, summary } from '../test/fixtures'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

/** A signed-in user whose favorites the API keeps, starting with `bug-hunter` or not. */
function signedIn(saved: boolean) {
  const calls: string[] = []
  let favorite = saved
  mockApi({
    '/api/v1/auth/me': () => Response.json(ADA),
    '/api/v1/agents': () => page([summary()]),
    '/api/v1/favorites/ids': () =>
      Response.json({ items: favorite ? [{ kind: 'agent', item_id: 'a1' }] : [] }),
    '/api/v1/favorites/agent/a1': (_url, init) => {
      calls.push(init?.method ?? 'GET')
      favorite = init?.method === 'PUT'
      return new Response(null, { status: 204 })
    },
  })
  return calls
}

describe('FavoriteButton', () => {
  it('sends anonymous visitors to sign in, coming back to the same list', async () => {
    mockApi({ '/api/v1/agents': () => page([summary()]) })
    const router = renderRoute('/agents/categories/bug-hunting?q=bug')

    fireEvent.click(await screen.findByRole('button', { name: 'Add bug-hunter to favorites' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/login')
    })
    expect(router.state.location.search).toBe(
      `?${new URLSearchParams({ next: '/agents/categories/bug-hunting?q=bug' }).toString()}`,
    )
  })

  it('saves an item as a favorite', async () => {
    const calls = signedIn(false)
    renderRoute('/agents/categories/bug-hunting')

    fireEvent.click(await screen.findByRole('button', { name: 'Add bug-hunter to favorites' }))

    expect(
      await screen.findByRole('button', { name: 'Remove bug-hunter from favorites' }),
    ).toBeVisible()
    expect(calls).toEqual(['PUT'])
  })

  it('removes a favorite', async () => {
    const calls = signedIn(true)
    renderRoute('/agents/categories/bug-hunting')

    fireEvent.click(await screen.findByRole('button', { name: 'Remove bug-hunter from favorites' }))

    expect(await screen.findByRole('button', { name: 'Add bug-hunter to favorites' })).toBeVisible()
    expect(calls).toEqual(['DELETE'])
  })

  it('takes the mark back and says why when saving fails', async () => {
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/agents': () => page([summary()]),
      '/api/v1/favorites/ids': () => Response.json({ items: [] }),
      '/api/v1/favorites/agent/a1': () =>
        Response.json(
          { error: { code: 'favorites_limit_reached', message: 'You can keep up to 1000.' } },
          { status: 409 },
        ),
    })
    renderRoute('/agents/categories/bug-hunting')

    fireEvent.click(await screen.findByRole('button', { name: 'Add bug-hunter to favorites' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('You can keep up to 1000.')
    expect(screen.getByRole('button', { name: 'Add bug-hunter to favorites' })).toBeVisible()
  })

  it('is labelled on the item detail', async () => {
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADA),
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () => page([summary()]),
      '/api/v1/agents/a1': () => Response.json(detail()),
      '/api/v1/favorites/ids': () => Response.json({ items: [{ kind: 'agent', item_id: 'a1' }] }),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByRole('button', { name: 'Remove from favorites' })).toBeVisible()
  })
})
