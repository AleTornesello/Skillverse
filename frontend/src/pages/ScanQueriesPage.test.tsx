import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import type { UserRead } from '../api/auth'
import type { ScanQueryRead } from '../api/scanQueries'
import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

const ADMIN: UserRead = {
  ...ADA,
  role: 'admin',
  permissions: [...ADA.permissions, 'scan-queries:manage'],
}
const URL_PATH = '/api/v1/scan-queries'

function scanQuery(id: string, query: string, enabled = true): ScanQueryRead {
  const at = '2026-12-22T10:00:00Z'
  return { id, query, enabled, created_at: at, updated_at: at }
}

/** An API that keeps its queries; returns the changes it was asked for. */
function withQueries(...initial: ScanQueryRead[]) {
  let queries = initial
  const calls: [string, string, unknown?][] = []
  const one = (id: string) => (_url: URL, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    if (method === 'DELETE') {
      calls.push([method, id])
      queries = queries.filter((query) => query.id !== id)
      return new Response(null, { status: 204 })
    }
    const changes = JSON.parse(init?.body as string) as Partial<ScanQueryRead>
    calls.push([method, id, changes])
    queries = queries.map((query) => (query.id === id ? { ...query, ...changes } : query))
    return Response.json(queries.find((query) => query.id === id))
  }
  mockApi({
    '/api/v1/auth/me': () => Response.json(ADMIN),
    [URL_PATH]: (_url, init) => {
      if (init?.method !== 'POST') return page(queries)
      const { query } = JSON.parse(init.body as string) as { query: string }
      calls.push(['POST', query])
      if (queries.some((other) => other.query === query)) {
        return Response.json(
          { error: { code: 'scan_query_exists', message: 'Exists' } },
          { status: 409 },
        )
      }
      const added = scanQuery('new', query)
      queries = [...queries, added]
      return Response.json(added, { status: 201 })
    },
    ...Object.fromEntries(initial.map(({ id }) => [`${URL_PATH}/${id}`, one(id)])),
  })
  renderRoute('/admin/scan-queries')
  return calls
}

const card = async (query: string) => within(await screen.findByRole('listitem', { name: query }))
const press = (name: string, scope: Pick<typeof screen, 'getByRole'> = screen) =>
  fireEvent.click(scope.getByRole('button', { name }))

const SKILLS = scanQuery('q0', 'filename:SKILL.md')
const AGENTS = scanQuery('q1', 'path:.claude/agents', false)

describe('ScanQueriesPage', () => {
  it('shows which queries are enabled', async () => {
    withQueries(SKILLS, AGENTS)

    expect((await card(SKILLS.query)).getByText('Enabled')).toBeInTheDocument()
    expect((await card(AGENTS.query)).getByText('Disabled')).toBeInTheDocument()
  })

  it('shows the id of each query, to copy it', async () => {
    const writeText = vi.fn(() => Promise.resolve())
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    withQueries(SKILLS)

    const row = await card(SKILLS.query)
    expect(row.getByText('q0')).toBeInTheDocument()
    fireEvent.click(row.getByRole('button', { name: /the id of filename:SKILL\.md$/ }))

    expect(await row.findByRole('status')).toHaveTextContent('Copied')
    expect(writeText).toHaveBeenCalledWith('q0')
  })

  it('adds a query', async () => {
    const calls = withQueries()

    expect(await screen.findByText(/There are no queries/)).toBeInTheDocument()
    const input = screen.getByLabelText('Add a query')
    expect(screen.getByRole('button', { name: 'Add query' })).toBeDisabled()
    fireEvent.change(input, { target: { value: ' path:.cursor ' } })
    press('Add query')

    expect((await card('path:.cursor')).getByText('Enabled')).toBeInTheDocument()
    expect(calls).toEqual([['POST', 'path:.cursor']])
    await waitFor(() => {
      expect(input).toHaveValue('')
    })
  })

  it('says when a query is already there, keeping the text', async () => {
    withQueries(SKILLS)

    await card(SKILLS.query)
    const input = screen.getByLabelText('Add a query')
    fireEvent.change(input, { target: { value: SKILLS.query } })
    press('Add query')

    expect(await screen.findByRole('alert')).toHaveTextContent('already in the list')
    expect(input).toHaveValue(SKILLS.query)
  })

  it('disables a query and enables it again', async () => {
    const calls = withQueries(SKILLS)

    press('Disable', await card(SKILLS.query))
    const enable = await screen.findByRole('button', { name: 'Enable' })
    await waitFor(() => {
      expect(enable).toBeEnabled()
    })
    fireEvent.click(enable)

    expect(await screen.findByRole('button', { name: 'Disable' })).toBeInTheDocument()
    expect(calls).toEqual([
      ['PATCH', 'q0', { enabled: false }],
      ['PATCH', 'q0', { enabled: true }],
    ])
  })

  it('edits a query', async () => {
    const calls = withQueries(SKILLS)

    press('Edit', await card(SKILLS.query))
    const input = screen.getByLabelText('Query')
    expect(input).toHaveValue(SKILLS.query)
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    fireEvent.change(input, { target: { value: 'filename:AGENT.md' } })
    press('Save')

    await card('filename:AGENT.md')
    expect(calls).toEqual([['PATCH', 'q0', { query: 'filename:AGENT.md' }]])
  })

  it('cancels an edit', async () => {
    const calls = withQueries(SKILLS)

    press('Edit', await card(SKILLS.query))
    fireEvent.change(screen.getByLabelText('Query'), { target: { value: 'x' } })
    press('Cancel')

    await card(SKILLS.query)
    expect(calls).toEqual([])
  })

  it('removes a query only after a confirmation', async () => {
    const calls = withQueries(SKILLS, AGENTS)

    press('Remove', await card(SKILLS.query))
    press('Cancel', within(screen.getByRole('dialog')))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(calls).toEqual([])

    press('Remove', await card(SKILLS.query))
    const dialog = within(screen.getByRole('dialog', { name: 'Remove this query?' }))
    expect(dialog.getByText(SKILLS.query)).toBeInTheDocument()
    press('Remove query', dialog)

    await waitFor(() => {
      expect(screen.queryByRole('listitem', { name: SKILLS.query })).not.toBeInTheDocument()
    })
    expect(screen.getByRole('listitem', { name: AGENTS.query })).toBeInTheDocument()
    expect(calls).toEqual([['DELETE', 'q0']])
  })

  it('says when a change failed', async () => {
    mockApi({
      '/api/v1/auth/me': () => Response.json(ADMIN),
      [URL_PATH]: () => page([SKILLS]),
      [`${URL_PATH}/q0`]: () => new Response('boom', { status: 500 }),
    })
    renderRoute('/admin/scan-queries')

    press('Disable', await card(SKILLS.query))

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not save the change')
  })

  it('is closed to normal users', async () => {
    const requested = mockApi({ '/api/v1/auth/me': () => Response.json(ADA) })

    renderRoute('/admin/scan-queries')

    expect(await screen.findByRole('alert')).toHaveTextContent('does not have access')
    expect(requested.map((url) => url.pathname)).not.toContain(URL_PATH)
  })
})
