import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { detail, repository, summary } from '../test/fixtures'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

const items = [
  summary(),
  summary({ id: 'a2', name: 'test-writer', category: 'qa', model_family: 'gpt', model: null }),
]

function mockRepository() {
  return mockApi({
    '/api/v1/repositories/acme/tools': () => Response.json(repository),
    '/api/v1/repositories/acme/tools/agents': () => page(items),
    '/api/v1/agents/a1': () => Response.json(detail()),
    '/api/v1/agents/a2': () =>
      Response.json(
        detail({ id: 'a2', name: 'test-writer', category: 'qa', body: 'Write the tests.' }),
      ),
  })
}

describe('RepositoryPage', () => {
  it('shows the selected item full text and the project items by category', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByRole('heading', { level: 1, name: 'acme/tools' })).toBeVisible()
    expect(await screen.findByRole('heading', { level: 1, name: 'Bug hunter' })).toBeVisible()
    expect(screen.getByText('You hunt bugs.')).toBeVisible()

    const nav = screen.getByRole('navigation', { name: 'Agents in this project' })
    expect(within(nav).getByRole('heading', { name: 'Bug hunting' })).toBeVisible()
    expect(within(nav).getByRole('heading', { name: 'QA' })).toBeVisible()
    expect(within(nav).getByRole('link', { name: 'bug-hunter' })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })

  it('switches to another item of the project', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const nav = await screen.findByRole('navigation', { name: 'Agents in this project' })
    fireEvent.click(within(nav).getByRole('link', { name: 'test-writer' }))

    expect(await screen.findByText('Write the tests.')).toBeVisible()
  })

  it('selects the first item when none is given', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools')

    expect(await screen.findByText('You hunt bugs.')).toBeVisible()
  })

  it('shows an empty state for a kind the project does not have', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/skills': () => page([]),
    })
    renderRoute('/repositories/acme/tools?kind=skill')

    expect(await screen.findByText('This project has no skills.')).toBeVisible()
  })

  it('shows not found for an unknown project', async () => {
    mockApi({})
    renderRoute('/repositories/acme/missing')

    expect(await screen.findByRole('alert')).toHaveTextContent('Not found.')
  })

  it('does not render raw HTML from the definition', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () => page([summary()]),
      '/api/v1/agents/a1': () =>
        Response.json(detail({ body: 'Safe text <img src=x onerror="alert(1)"> end' })),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByText(/Safe text/)).toBeVisible()
    expect(document.body.querySelector('img')).toBeNull()
  })
})
