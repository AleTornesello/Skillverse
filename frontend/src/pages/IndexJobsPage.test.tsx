import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { UserRead } from '../api/auth'
import type { IndexJobDetailRead } from '../api/indexJobs'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

const ADMIN: UserRead = {
  ...ADA,
  role: 'admin',
  permissions: [...ADA.permissions, 'index-jobs:read'],
}

const JOB: IndexJobDetailRead = {
  id: 'j1',
  status: 'partial',
  stats: {
    repositories_found: 1234,
    repositories_indexed: 20,
    repositories_unchanged: 30,
    repositories_failed: 4,
    items_upserted: 56,
    items_removed: 7,
  },
  repositories_pending: 8,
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

  it.each([
    ['admins', ADMIN, 1],
    ['normal users', ADA, 0],
  ])('is linked in the account menu for %s', async (_who, user, links) => {
    mockApi({ '/api/v1/auth/me': () => Response.json(user) })

    renderRoute('/stats')
    fireEvent.click(await screen.findByLabelText('Account: ada'))

    expect(screen.queryAllByRole('link', { name: 'Index jobs' })).toHaveLength(links)
  })
})
