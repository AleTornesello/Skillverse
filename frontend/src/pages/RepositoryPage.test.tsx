import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { ItemVariant } from '../api/catalog'
import { detail, repository, summary, workflowDetail } from '../test/fixtures'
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

const never = () => new Promise(() => undefined) as never

describe('RepositoryPage', () => {
  it('shows a skeleton of the whole page while the project loads', () => {
    mockApi({ '/api/v1/repositories/acme/tools': never })
    renderRoute('/repositories/acme/tools')

    expect(screen.getByText('Loading project…')).toBeInTheDocument()
    expect(document.querySelector('.repo-header .skeleton')).not.toBeNull()
    expect(document.querySelector('.repo-nav .skeleton')).not.toBeNull()
    expect(document.querySelector('.item-detail .skeleton')).not.toBeNull()
  })

  it('shows skeletons for the side list and the item while they load', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': never,
    })
    renderRoute('/repositories/acme/tools?kind=agent')

    expect(await screen.findByText('Loading agents…')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'acme/tools' })).toBeVisible()
    expect(document.querySelector('.repo-nav .skeleton')).not.toBeNull()
  })

  it('shows a skeleton of the item while its text loads', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () => page(items),
      '/api/v1/agents/a1': never,
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByText('Loading agent…')).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Agents in this project' })).toBeVisible()
    expect(document.querySelector('.item-detail .skeleton')).not.toBeNull()
  })

  it('shows the selected item full text and the project items by category', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByRole('heading', { level: 1, name: 'acme/tools' })).toBeVisible()
    expect(await screen.findByRole('heading', { level: 1, name: 'Bug hunter' })).toBeVisible()
    expect(screen.getByText('You hunt bugs.')).toBeVisible()

    const nav = screen.getByRole('navigation', { name: 'Agents in this project' })
    expect(within(nav).getByRole('heading', { name: 'Bug hunting' })).toBeVisible()
    expect(within(nav).getByRole('heading', { name: 'QA' })).toBeVisible()
    expect(within(nav).getByRole('link', { name: /^bug-hunter/ })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })

  it('sets the title and preview tags of the shared item', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    await waitFor(() => {
      expect(document.title).toBe('bug-hunter · agent in acme/tools | Skillverse')
    })
    const meta = (key: string) =>
      document.head.querySelector<HTMLMetaElement>(`meta[property="${key}"]`)?.content
    expect(meta('og:title')).toBe('bug-hunter · agent in acme/tools')
    expect(meta('og:description')).toBe('Finds bugs in pull requests.')
    expect(meta('og:url')).toBe(
      `${window.location.origin}/repositories/acme/tools?kind=agent&item=a1`,
    )
    expect(document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href).toBe(
      `${window.location.origin}/repositories/acme/tools?kind=agent&item=a1`,
    )
  })

  it('switches to another item of the project', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const nav = await screen.findByRole('navigation', { name: 'Agents in this project' })
    fireEvent.click(within(nav).getByRole('link', { name: /^test-writer/ }))

    expect(await screen.findByText('Write the tests.')).toBeVisible()
  })

  it('keeps the side list collapsed behind a toggle until opened', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const toggle = await screen.findByRole('button', { name: /Agents in this project \(2\)/ })
    const list = document.getElementById(toggle.getAttribute('aria-controls') ?? '')
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(list).toHaveClass('repo-list--collapsed')

    fireEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(list).not.toHaveClass('repo-list--collapsed')

    // Picking an item folds the list away again, so the item is what comes into view.
    const nav = screen.getByRole('navigation', { name: 'Agents in this project' })
    fireEvent.click(within(nav).getByRole('link', { name: /^test-writer/ }))
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(list).toHaveClass('repo-list--collapsed')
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

  it('opens on the workflows of a project that only has workflows', async () => {
    const workflow = workflowDetail()
    mockApi({
      '/api/v1/repositories/acme/tools': () =>
        Response.json({ ...repository, agents_count: 0, workflows_count: 1 }),
      '/api/v1/repositories/acme/tools/workflows': () => page([workflow]),
      '/api/v1/workflows/w1': () => Response.json(workflow),
    })
    renderRoute('/repositories/acme/tools')

    expect(await screen.findByRole('heading', { level: 2, name: 'Issue Triage' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Workflows (1)' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    const runs = screen.getByRole('region', { name: 'How the workflow runs' })
    expect(within(runs).getByText('schedule: daily')).toBeVisible()
    expect(within(runs).getByText('Claude')).toBeVisible()
    expect(within(runs).getByText('add-labels')).toBeVisible()
    expect(within(runs).getByText('issues: read')).toBeVisible()
    expect(screen.getByRole('heading', { name: 'Use this agentic workflow' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Download .md' })).toBeVisible()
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

  it('shows a model chip next to each item of the side list', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () =>
        page([
          summary(),
          summary({ id: 'a2', name: 'mystery', model_family: 'unknown', model: null }),
        ]),
      '/api/v1/agents/a1': () => Response.json(detail()),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const nav = await screen.findByRole('navigation', { name: 'Agents in this project' })
    const claude = within(nav).getByRole('img', { name: 'Made for: Claude' })
    expect(claude).toHaveAttribute('data-family', 'claude')
    expect(claude.querySelector('svg')).not.toBeNull()
    const unknown = within(nav).getByRole('img', { name: 'Made for: Unspecified model' })
    expect(unknown).toHaveTextContent('?')
  })

  it('flags items with warnings in the side list', async () => {
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () =>
        page([
          summary({ last_activity_at: '2020-01-01T00:00:00Z' }),
          summary({ id: 'a2', name: 'fresh', last_activity_at: new Date().toISOString() }),
        ]),
      '/api/v1/agents/a1': () => Response.json(detail()),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const nav = await screen.findByRole('navigation', { name: 'Agents in this project' })
    const warning = within(nav).getByRole('img', { name: 'Has warnings' })
    expect(within(nav).getByRole('link', { name: /bug-hunter/ })).toContainElement(warning)
  })

  it('shows when an item found in one place was last changed', async () => {
    const variants: ItemVariant[] = [
      {
        path: '.claude/agents/bug-hunter.md',
        html_url: 'https://github.com/acme/tools/blob/sha/.claude/agents/bug-hunter.md',
        tool: 'claude-code',
        model_family: 'claude',
        model: null,
        last_commit_at: '2026-11-20T10:00:00Z',
      },
    ]
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () => page([summary({ variants })]),
      '/api/v1/agents/a1': () => Response.json(detail({ variants })),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    const path = await screen.findByRole('link', { name: '.claude/agents/bug-hunter.md' })
    expect(path.closest('p')).toHaveTextContent(/· updated Nov 20, 2026/)
  })

  it('lists every place an item is found in the project', async () => {
    const sources: [string, ItemVariant['tool'], ItemVariant['model_family']][] = [
      ['.claude', 'claude-code', 'claude'],
      ['.cursor', 'cursor', 'unknown'],
      ['.opencode', 'opencode', 'unknown'],
    ]
    const variants: ItemVariant[] = sources.map(([folder, tool, family]) => ({
      path: `${folder}/skills/a11y-audit/SKILL.md`,
      html_url: `https://github.com/acme/tools/blob/sha/${folder}/skills/a11y-audit/SKILL.md`,
      tool,
      model_family: family,
      model: null,
    }))
    const item = summary({ name: 'a11y-audit', variants })
    mockApi({
      '/api/v1/repositories/acme/tools': () => Response.json(repository),
      '/api/v1/repositories/acme/tools/agents': () => page([item]),
      '/api/v1/agents/a1': () => Response.json(detail({ ...item })),
    })
    renderRoute('/repositories/acme/tools?kind=agent&item=a1')

    expect(await screen.findByText('Found in 3 places in this project')).toBeVisible()
    expect(
      screen.getByRole('link', { name: '.cursor/skills/a11y-audit/SKILL.md' }),
    ).toHaveAttribute('href', variants[1]?.html_url)
    const nav = screen.getByRole('navigation', { name: 'Agents in this project' })
    expect(within(nav).getAllByRole('link')).toHaveLength(1)
    // One chip per file found; files without an identified model show a question mark.
    const chips = within(nav).getAllByRole('img')
    expect(chips.map((chip) => chip.getAttribute('aria-label'))).toEqual([
      'Made for: Claude',
      'Made for: Unspecified model',
      'Made for: Unspecified model',
    ])
  })

  it('shows the full path to the selected item in the breadcrumb', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent&item=a2')

    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' })
    expect(await within(breadcrumb).findByText('test-writer')).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(within(breadcrumb).getByRole('link', { name: 'Home' })).toHaveAttribute('href', '/')
    expect(within(breadcrumb).getByRole('link', { name: 'Agents' })).toHaveAttribute(
      'href',
      '/agents',
    )
    expect(within(breadcrumb).getByRole('link', { name: 'QA' })).toHaveAttribute(
      'href',
      '/agents/categories/qa',
    )
    expect(within(breadcrumb).getByRole('link', { name: 'acme/tools' })).toHaveAttribute(
      'href',
      '/repositories/acme/tools?kind=agent',
    )
  })

  it('does not label the header as a project', async () => {
    mockRepository()
    renderRoute('/repositories/acme/tools?kind=agent')

    expect(await screen.findByRole('heading', { level: 1, name: 'acme/tools' })).toBeVisible()
    expect(screen.queryByText('Project', { exact: true })).not.toBeInTheDocument()
  })
})
