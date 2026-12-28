import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Permission, UserRead } from '../api/auth'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

function openAs(permissions: Permission[], url: string) {
  const user: UserRead = { ...ADA, permissions: [...ADA.permissions, ...permissions] }
  mockApi({
    '/api/v1/auth/me': () => Response.json(user),
    '/api/v1/index-jobs': () => page([]),
    '/api/v1/reports': () => page([]),
  })
  return renderRoute(url)
}

const menu = () => screen.findByRole('navigation', { name: 'Admin' })

describe('AdminPage', () => {
  it('opens the first section and switches between them from the menu', async () => {
    const router = openAs(['index-jobs:read', 'reports:manage'], '/admin')

    const links = within(await menu())
    expect(await screen.findByRole('heading', { name: 'Index jobs' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/admin/index-jobs')
    expect(links.getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Index jobs',
      'Reports',
    ])

    fireEvent.click(links.getByRole('link', { name: 'Reports' }))

    expect(await screen.findByRole('heading', { name: 'Reports' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Index jobs' })).not.toBeInTheDocument()
    expect(links.getByRole('link', { name: 'Reports' })).toHaveAttribute('aria-current', 'page')
    expect(router.state.location.pathname).toBe('/admin/reports')
  })

  it('switches sections from the dropdown of narrow screens', async () => {
    const router = openAs(['index-jobs:read', 'reports:manage'], '/admin')

    const select = await screen.findByRole('combobox', { name: 'Admin section' })
    expect(select).toHaveDisplayValue('Index jobs')
    fireEvent.change(select, { target: { value: '/admin/reports' } })

    expect(await screen.findByRole('heading', { name: 'Reports' })).toBeInTheDocument()
    expect(select).toHaveDisplayValue('Reports')
    expect(router.state.location.pathname).toBe('/admin/reports')
  })

  it('lists only the sections the user may open', async () => {
    const router = openAs(['reports:manage'], '/admin')

    expect(within(await menu()).getAllByRole('link')).toHaveLength(1)
    expect(router.state.location.pathname).toBe('/admin/reports')
  })

  it('refuses a section the user may not open, keeping the menu', async () => {
    openAs(['reports:manage'], '/admin/index-jobs')

    expect(await screen.findByRole('alert')).toHaveTextContent('does not have access')
    expect(await menu()).toBeInTheDocument()
    expect(screen.getByRole('combobox')).toHaveDisplayValue('Choose a section')
  })

  it('is closed to normal users', async () => {
    openAs([], '/admin')

    expect(await screen.findByRole('alert')).toHaveTextContent('does not have access')
    expect(screen.queryByRole('navigation', { name: 'Admin' })).not.toBeInTheDocument()
  })

  it('sends anonymous visitors to sign in, then back', async () => {
    mockApi({})
    const router = renderRoute('/admin/reports')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/login')
    })
    expect(router.state.location.search).toBe('?next=%2Fadmin%2Freports')
  })

  it.each<[string, Permission[], number]>([
    ['admins', ['index-jobs:read'], 1],
    ['normal users', [], 0],
  ])('is linked in the account menu for %s', async (_who, permissions, links) => {
    openAs(permissions, '/stats')

    fireEvent.click(await screen.findByLabelText('Account: ada'))

    expect(screen.queryAllByRole('link', { name: 'Admin' })).toHaveLength(links)
  })
})
