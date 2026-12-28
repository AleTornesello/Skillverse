import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { UserRead } from '../api/auth'
import type { IndexJobDetailRead, QueryTrace, ScanOptions } from '../api/indexJobs'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

const ADMIN: UserRead = {
  ...ADA,
  role: 'admin',
  permissions: [...ADA.permissions, 'index-jobs:read'],
}

const TRACE: QueryTrace = {
  query: 'path:.claude/agents',
  status: 'succeeded',
  first_page: 3,
  pages_read: 2,
  total_results: 8412,
  repositories_found: 67,
  error: null,
  started_at: '2026-12-22T10:00:02Z',
  finished_at: '2026-12-22T10:00:08Z',
}

const JOB: IndexJobDetailRead = {
  id: 'j1',
  status: 'partial',
  search_params: null,
  stats: {
    repositories_found: 1234,
    repositories_indexed: 20,
    repositories_unchanged: 30,
    repositories_failed: 4,
    items_upserted: 56,
    items_removed: 7,
  },
  repositories_pending: 8,
  query_traces: [],
  error: 'time budget exhausted',
  started_at: '2026-12-22T10:00:00Z',
  finished_at: '2026-12-22T10:04:05Z',
}

const asAdmin = { '/api/v1/auth/me': () => Response.json(ADMIN) }

describe('IndexJobsPage', () => {
  it('shows each scan with its outcome and counts', async () => {
    mockApi({
      ...asAdmin,
      '/api/v1/index-jobs': () =>
        page([{ ...JOB, id: 'j2', status: 'running', error: null, finished_at: null }, JOB]),
    })

    renderRoute('/admin/index-jobs')

    const table = await screen.findByRole('table')
    const [, , running, partial, reason] = within(table).getAllByRole('row')
    const cells = (row: HTMLElement | undefined) =>
      within(row as HTMLElement)
        .getAllByRole('cell')
        .map((cell) => cell.textContent)
    expect(cells(running)).toEqual(['Running', ...Array<string>(8).fill('–')])
    expect(cells(partial)).toEqual([
      'Partial',
      '4m 5s',
      (1234).toLocaleString(),
      '20',
      '30',
      '4',
      '8',
      '56',
      '7',
    ])
    expect(cells(reason)).toEqual(['time budget exhausted'])
  })

  it('shows the filter and pagination each scan ran with', async () => {
    mockApi({
      ...asAdmin,
      '/api/v1/index-jobs': () =>
        page([
          {
            ...JOB,
            search_params: {
              queries: ['filename:SKILL.md', 'extension:md'],
              start_page: 3,
              pages: 4,
              page_size: 100,
            },
          },
          {
            ...JOB,
            id: 'j2',
            error: null,
            search_params: { queries: null, start_page: null, pages: 2, page_size: 50 },
          },
          // Stored before scans kept their parameters.
          { ...JOB, id: 'j3' },
        ]),
    })

    renderRoute('/admin/index-jobs')

    const lists = await screen.findAllByLabelText('Scan parameters')
    const values = lists.map((list) =>
      within(list)
        .getAllByRole('definition')
        .map((value) => value.textContent),
    )
    expect(values).toEqual([
      ['filename:SKILL.md, extension:md', '3', '4', '100'],
      ['all', 'where the last scan stopped', '2', '50'],
    ])
  })

  it('shows the trace of each query', async () => {
    const limited: QueryTrace = {
      ...TRACE,
      query: 'filename:SKILL.md',
      status: 'partial',
      first_page: 7,
      pages_read: 1,
      repositories_found: 0,
      error: 'GitHub rate limit hit',
    }
    const skipped: QueryTrace = {
      query: 'extension:md',
      status: 'skipped',
      first_page: null,
      pages_read: 0,
      total_results: null,
      repositories_found: 0,
      error: 'GitHub rate limit hit',
      started_at: null,
      finished_at: null,
    }
    mockApi({
      ...asAdmin,
      '/api/v1/index-jobs': () =>
        page([
          { ...JOB, query_traces: [TRACE, limited, skipped] },
          { ...JOB, id: 'j2', query_traces: [{ ...skipped, status: 'pending', error: null }] },
        ]),
    })

    renderRoute('/admin/index-jobs')

    fireEvent.click(await screen.findByText('3 queries: 1 succeeded, 1 partial, 1 skipped'))
    expect(screen.getByText('1 query: 1 waiting')).toBeInTheDocument()
    const row = (name: RegExp) =>
      within(screen.getByRole('row', { name }))
        .getAllByRole('cell')
        .map((cell) => cell.textContent)
    const time = new Intl.DateTimeFormat(undefined, { timeStyle: 'medium' }).format(
      new Date('2026-12-22T10:00:02Z'),
    )
    const total = (8412).toLocaleString()
    expect(row(/^path:.claude/)).toEqual(['Succeeded', time, '6s', '3–4', total, '67'])
    expect(row(/^filename:SKILL/)).toEqual(['Partial', time, '6s', '7', total, '0'])
    expect(row(/^extension:md ?Not started: GitHub rate limit hit\./)).toEqual([
      'Skipped',
      ...Array<string>(5).fill('–'),
    ])
    expect(screen.getByText(/The next scan searches these results again/)).toBeInTheDocument()
  })

  it('goes through the pages', async () => {
    const requested = mockApi({
      ...asAdmin,
      '/api/v1/index-jobs': () => page([JOB], { total: 21 }),
    })

    renderRoute('/admin/index-jobs')
    fireEvent.click(await screen.findByRole('button', { name: 'Next' }))

    await waitFor(() => {
      expect(requested.map((url) => url.search)).toContain('?page=2&page_size=20')
    })
  })

  it('says when no scan has run', async () => {
    mockApi({ ...asAdmin, '/api/v1/index-jobs': () => page([]) })

    renderRoute('/admin/index-jobs')

    expect(await screen.findByText('No scan has run yet.')).toBeInTheDocument()
  })

  it('reports a failed load', async () => {
    mockApi({ ...asAdmin, '/api/v1/index-jobs': () => new Response('boom', { status: 500 }) })

    renderRoute('/admin/index-jobs')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
  })

  it('is closed to normal users', async () => {
    const requested = mockApi({ '/api/v1/auth/me': () => Response.json(ADA) })

    renderRoute('/admin/index-jobs')

    expect(await screen.findByRole('alert')).toHaveTextContent('does not have access')
    expect(requested.map((url) => url.pathname)).not.toContain('/api/v1/index-jobs')
  })
})

describe('Starting a scan', () => {
  const OPTIONS: ScanOptions = {
    queries: ['path:.claude/agents', 'filename:SKILL.md', 'extension:md'].map((query, index) => ({
      id: `q${String(index)}`,
      query,
      enabled: true,
      created_at: '2026-12-22T10:00:00Z',
      updated_at: '2026-12-22T10:00:00Z',
    })),
    default_pages: 2,
    max_pages: 10,
    default_page_size: 50,
    max_page_size: 100,
    max_results: 1000,
  }
  const RUNNER: UserRead = { ...ADMIN, permissions: [...ADMIN.permissions, 'index-jobs:run'] }
  const asRunner = {
    '/api/v1/auth/me': () => Response.json(RUNNER),
    '/api/v1/index-jobs': () => page([JOB]),
    '/api/v1/index-jobs/options': () => Response.json(OPTIONS),
  }
  const accepted = () => Response.json({ status: 'running' }, { status: 202 })
  const startButton = () => screen.findByRole('button', { name: 'Start scan' })
  const started = (requested: URL[]) =>
    requested.filter((url) => url.pathname === '/api/v1/index-jobs/manual').map((url) => url.search)

  it('keeps the defaults when nothing is filled in', async () => {
    const requested = mockApi({ ...asRunner, '/api/v1/index-jobs/manual': accepted })

    renderRoute('/admin/index-jobs')
    fireEvent.click(await startButton())

    expect(await screen.findByRole('status')).toHaveTextContent('Scan started')
    expect(started(requested)).toEqual([''])
  })

  it('sends the queries and pages chosen, then reloads the list', async () => {
    const requested = mockApi({ ...asRunner, '/api/v1/index-jobs/manual': accepted })

    renderRoute('/admin/index-jobs')
    fireEvent.click(await screen.findByRole('checkbox', { name: 'filename:SKILL.md' }))
    const fill = (label: string, value: string) => {
      fireEvent.change(screen.getByLabelText(label), { target: { value } })
    }
    fill('Pages per query', '4')
    fill('Results per page', '100')
    // GitHub stops at 1,000 results.
    expect(screen.getByLabelText('Start page')).toHaveAttribute('max', '10')
    fill('Start page', '3')
    const lists = () => requested.filter((url) => url.pathname === '/api/v1/index-jobs').length
    const before = lists()
    fireEvent.click(await startButton())

    expect(await screen.findByRole('status')).toBeInTheDocument()
    expect(started(requested)).toEqual([
      '?queries=q0&queries=q2&start_page=3&pages=4&page_size=100',
    ])
    await waitFor(() => {
      expect(lists()).toBeGreaterThan(before)
    })
  })

  it('needs at least one query', async () => {
    mockApi(asRunner)

    renderRoute('/admin/index-jobs')
    const button = await startButton()
    screen.getAllByRole('checkbox').forEach((checkbox) => fireEvent.click(checkbox))

    expect(button).toBeDisabled()
    expect(screen.getByText('Pick at least one query.')).toBeInTheDocument()
  })

  it('says when no query is enabled', async () => {
    mockApi({
      ...asRunner,
      '/api/v1/index-jobs/options': () => Response.json({ ...OPTIONS, queries: [] }),
    })

    renderRoute('/admin/index-jobs')

    expect(await screen.findByText(/No query is enabled/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Start scan' })).not.toBeInTheDocument()
  })

  it('says why a scan did not start', async () => {
    mockApi({
      ...asRunner,
      '/api/v1/index-jobs/manual': () =>
        Response.json(
          { error: { code: 'scan_running', message: 'A scan is already running.' } },
          { status: 409 },
        ),
    })

    renderRoute('/admin/index-jobs')
    fireEvent.click(await startButton())

    expect(await screen.findByRole('alert')).toHaveTextContent('A scan is already running.')
  })

  it('is hidden without the permission', async () => {
    mockApi({ ...asRunner, ...asAdmin })

    renderRoute('/admin/index-jobs')

    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Start a scan' })).not.toBeInTheDocument()
  })
})
