import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { detail } from '../../test/fixtures'
import { mockApi } from '../../test/mockApi'
import { renderWithProviders } from '../../test/renderWithProviders'
import { InstallPanel } from './InstallPanel'

const skill = detail({
  id: 's1',
  kind: 'skill',
  name: 'pdf',
  path: '.claude/skills/pdf/SKILL.md',
  commit_sha: 'abc',
})

describe('InstallPanel', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'URL',
      Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() }),
    )
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('downloads a skill as a zip from the API', async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    const requested = mockApi({
      '/api/v1/skills/s1/download': () =>
        new Response('zip', {
          headers: { 'Content-Disposition': 'attachment; filename="pdf.zip"' },
        }),
    })
    renderWithProviders(<InstallPanel item={skill} />)

    fireEvent.click(screen.getByRole('button', { name: 'Download .zip' }))

    await vi.waitFor(() => {
      expect(click).toHaveBeenCalled()
    })
    expect(requested.map((url) => url.pathname)).toEqual(['/api/v1/skills/s1/download'])
    const link = click.mock.contexts[0] as HTMLAnchorElement
    expect(link.download).toBe('pdf.zip')
  })

  it('shows why a download failed', async () => {
    mockApi({
      '/api/v1/skills/s1/download': () =>
        Response.json(
          { error: { code: 'download_too_large', message: 'This skill has 300 files.' } },
          { status: 422 },
        ),
    })
    renderWithProviders(<InstallPanel item={skill} />)

    fireEvent.click(screen.getByRole('button', { name: 'Download .zip' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('This skill has 300 files.')
  })

  it('lists Claude, ChatGPT and a gh command for the chosen agent', () => {
    renderWithProviders(<InstallPanel item={skill} />)

    expect(screen.getByText('Claude (desktop and web)')).toBeInTheDocument()
    expect(screen.getByText('ChatGPT')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Agent'), { target: { value: 'codex' } })
    expect(
      screen.getByText(
        'gh skill install acme/tools .claude/skills/pdf/SKILL.md --pin abc --agent codex --allow-hidden-dirs',
      ),
    ).toBeInTheDocument()
  })

  it('hides the app list for an agent no app can install', () => {
    renderWithProviders(
      <InstallPanel item={detail({ path: 'docs/agents/x.md', tool: 'unknown' })} />,
    )

    expect(screen.getByRole('button', { name: 'Download file' })).toBeInTheDocument()
    expect(screen.queryByText('Add it to an app')).not.toBeInTheDocument()
  })
})
