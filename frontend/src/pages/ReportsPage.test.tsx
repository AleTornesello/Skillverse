import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { UserRead } from '../api/auth'
import type { ReportRead } from '../api/reports'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

const ADMIN: UserRead = {
  ...ADA,
  role: 'admin',
  permissions: [...ADA.permissions, 'reports:manage'],
}
const REPORT: ReportRead = {
  id: 'r1',
  kind: 'skill',
  item_id: 's1',
  item_name: 'pdf',
  repo_full_name: 'acme/tools',
  reason: 'broken',
  message: 'Needs a tool that is gone',
  read_at: null,
  created_at: '2026-12-22T10:00:00Z',
  updated_at: '2026-12-22T10:00:00Z',
}
const asAdmin = { '/api/v1/auth/me': () => Response.json(ADMIN) }

/** An API that keeps whether the report was read. */
function withReport() {
  const calls: string[] = []
  let readAt: string | null = null
  mockApi({
    ...asAdmin,
    '/api/v1/reports': () => page([{ ...REPORT, read_at: readAt }]),
    '/api/v1/reports/r1/read': (_url, init) => {
      calls.push(init?.method ?? 'GET')
      readAt = init?.method === 'PUT' ? '2026-12-23T10:00:00Z' : null
      return new Response(null, { status: 204 })
    },
  })
  return calls
}

describe('ReportsPage', () => {
  it('shows each report with a link to its item', async () => {
    withReport()

    renderRoute('/admin/reports')

    expect(await screen.findByRole('link', { name: 'pdf' })).toHaveAttribute(
      'href',
      '/repositories/acme/tools?kind=skill&item=s1',
    )
    expect(screen.getByText('Broken or outdated')).toBeInTheDocument()
    expect(screen.getByText('Needs a tool that is gone')).toBeInTheDocument()
    expect(screen.getByText(/Skill in acme\/tools/)).toBeInTheDocument()
  })

  it('marks a report as read only with its button, and back', async () => {
    const calls = withReport()

    renderRoute('/admin/reports')
    const read = await screen.findByRole('button', { name: 'Mark as read' })
    expect(screen.getByText('Unread')).toBeInTheDocument()
    expect(calls).toEqual([])

    fireEvent.click(read)
    const unread = await screen.findByRole('button', { name: 'Mark as unread' })
    expect(screen.queryByText('Unread')).not.toBeInTheDocument()

    await waitFor(() => {
      expect(unread).toBeEnabled()
    })
    fireEvent.click(unread)
    expect(await screen.findByText('Unread')).toBeInTheDocument()
    expect(calls).toEqual(['PUT', 'DELETE'])
  })

  it('opening the item does not mark its report', async () => {
    const calls = withReport()

    renderRoute('/admin/reports')
    fireEvent.click(await screen.findByRole('link', { name: 'pdf' }))

    await waitFor(() => {
      expect(screen.queryByRole('heading', { name: 'Reports' })).not.toBeInTheDocument()
    })
    expect(calls).toEqual([])
  })

  it('says when marking failed', async () => {
    mockApi({
      ...asAdmin,
      '/api/v1/reports': () => page([REPORT]),
      '/api/v1/reports/r1/read': () => new Response('boom', { status: 500 }),
    })

    renderRoute('/admin/reports')
    fireEvent.click(await screen.findByRole('button', { name: 'Mark as read' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not update the report')
  })

  it('goes through the pages', async () => {
    const requested = mockApi({
      ...asAdmin,
      '/api/v1/reports': () => page([REPORT], { total: 21 }),
    })

    renderRoute('/admin/reports')
    fireEvent.click(await screen.findByRole('button', { name: 'Next' }))

    await waitFor(() => {
      expect(requested.map((url) => url.search)).toContain('?page=2&page_size=20')
    })
  })

  it('says when there are no reports', async () => {
    mockApi({ ...asAdmin, '/api/v1/reports': () => page([]) })

    renderRoute('/admin/reports')

    expect(await screen.findByText('No report has been sent yet.')).toBeInTheDocument()
  })

  it('is closed to normal users', async () => {
    const requested = mockApi({ '/api/v1/auth/me': () => Response.json(ADA) })

    renderRoute('/admin/reports')

    expect(await screen.findByRole('alert')).toHaveTextContent('does not have access')
    expect(requested.map((url) => url.pathname)).not.toContain('/api/v1/reports')
  })

  it.each([
    ['admins', ADMIN, 1],
    ['normal users', ADA, 0],
  ])('is linked in the account menu for %s', async (_who, user, links) => {
    mockApi({ '/api/v1/auth/me': () => Response.json(user) })

    renderRoute('/stats')
    fireEvent.click(await screen.findByLabelText('Account: ada'))

    expect(screen.queryAllByRole('link', { name: 'Reports' })).toHaveLength(links)
  })
})
