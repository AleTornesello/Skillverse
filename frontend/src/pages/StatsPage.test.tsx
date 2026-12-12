import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { PlatformStatsRead } from '../api/stats'
import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

function stats(overrides: Partial<PlatformStatsRead> = {}): PlatformStatsRead {
  return {
    items_total: 12_500,
    repositories_total: 840,
    owners_total: 610,
    stars_total: 1_250_000,
    kinds: [
      { kind: 'skill', count: 7000, categories: 24 },
      { kind: 'agent', count: 5400, categories: 25 },
      { kind: 'workflow', count: 100, categories: 1 },
    ],
    top_categories: [
      { slug: 'testing', name: 'Testing', count: 1500 },
      { slug: 'frontend', name: 'Frontend', count: 900 },
    ],
    model_families: [
      { model_family: 'claude', count: 9000 },
      { model_family: 'gpt', count: 800 },
    ],
    tools: [{ tool: 'claude-code', count: 8000 }],
    workflow_engines: [
      { name: 'copilot', count: 70 },
      { name: 'claude', count: 30 },
    ],
    languages: [{ name: 'Python', count: 300 }],
    activity: { last_7_days: 400, last_30_days: 1250, last_90_days: 3000, last_365_days: 9000 },
    most_starred_repositories: [
      {
        full_name: 'acme/tools',
        stars: 48_000,
        language: 'Python',
        skills_count: 3,
        agents_count: 2,
        workflows_count: 0,
      },
    ],
    largest_repositories: [
      {
        full_name: 'big/collection',
        stars: 10,
        language: null,
        skills_count: 1,
        agents_count: 0,
        workflows_count: 0,
      },
    ],
    generated_at: '2026-12-12T06:00:00Z',
    ...overrides,
  }
}

describe('StatsPage', () => {
  it('shows the totals of each kind, linking to their listings', async () => {
    mockApi({ '/api/v1/stats': () => Response.json(stats()) })
    renderRoute('/stats')

    expect(screen.getByRole('heading', { level: 1, name: 'Platform stats' })).toBeVisible()
    const agents = await screen.findByRole('link', { name: /^Agents\s*5,400\s*in 25 categories/ })
    expect(agents).toHaveAttribute('href', '/agents')
    expect(screen.getByRole('link', { name: /^Agentic workflows\s*100/ })).toHaveAttribute(
      'href',
      '/workflows',
    )
    expect(screen.getByText('by 610 publishers')).toBeVisible()
    expect(screen.getByText('1.3M')).toHaveAttribute('title', '1,250,000')
  })

  it('ranks categories, models, tools, engines and languages', async () => {
    mockApi({ '/api/v1/stats': () => Response.json(stats()) })
    renderRoute('/stats')

    const categories = await screen.findByRole('region', { name: 'Top categories' })
    const rows = within(categories).getAllByRole('listitem')
    expect(rows.map((row) => row.textContent)).toEqual(['Testing1,500', 'Frontend900'])
    expect(rows[0]).toHaveAttribute('title', 'Testing: 1,500 (12%)')
    const models = screen.getByRole('region', { name: 'AI models' })
    expect(within(models).getByText('Claude')).toBeVisible()
    const engines = screen.getByRole('region', { name: 'Workflow engines' })
    expect(within(engines).getByText('GitHub Copilot')).toBeVisible()
    expect(within(engines).getAllByRole('listitem')[0]).toHaveAttribute(
      'title',
      'GitHub Copilot: 70 (70%)',
    )
    const languages = screen.getByRole('region', { name: 'Repository languages' })
    expect(within(languages).getByText('Python')).toBeVisible()
  })

  it('shows recent activity and links to the top repositories', async () => {
    mockApi({ '/api/v1/stats': () => Response.json(stats()) })
    renderRoute('/stats')

    const activity = await screen.findByRole('region', { name: 'Recently updated' })
    expect(within(activity).getByText('1,250')).toBeVisible()
    expect(within(activity).getByText('10%')).toBeVisible()
    const starred = screen.getByRole('region', { name: 'Most starred repositories' })
    expect(within(starred).getByRole('link', { name: 'acme/tools' })).toHaveAttribute(
      'href',
      '/repositories/acme/tools',
    )
    expect(within(starred).getByText('5 items')).toBeVisible()
  })

  it('says when nothing has been indexed yet', async () => {
    mockApi({
      '/api/v1/stats': () =>
        Response.json(stats({ items_total: 0, kinds: [], top_categories: [] })),
    })
    renderRoute('/stats')

    expect(await screen.findByText(/Nothing has been indexed yet/)).toBeVisible()
  })

  it('reports a failure to load', async () => {
    mockApi({
      '/api/v1/stats': () =>
        Response.json({ error: { code: 'internal', message: 'boom' } }, { status: 500 }),
    })
    renderRoute('/stats')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
  })

  it('shows placeholders while loading', () => {
    mockApi({ '/api/v1/stats': () => new Promise(() => undefined) })
    renderRoute('/stats')

    expect(screen.getByText('Loading stats…')).toBeInTheDocument()
  })
})
