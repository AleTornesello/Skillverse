import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { detail, repository, summary } from '../../test/fixtures'
import { mockApi, page } from '../../test/mockApi'
import { renderRoute } from '../../test/renderWithProviders'

/** Opens the report dialog of `bug-hunter` as an anonymous visitor; returns what was sent. */
async function openDialog(answer: () => Response) {
  const sent: unknown[] = []
  mockApi({
    '/api/v1/repositories/acme/tools': () => Response.json(repository),
    '/api/v1/repositories/acme/tools/agents': () => page([summary()]),
    '/api/v1/agents/a1': () => Response.json(detail()),
    '/api/v1/reports': (_url, init) => {
      sent.push(JSON.parse(init?.body as string))
      return answer()
    },
  })
  renderRoute('/repositories/acme/tools?kind=agent&item=a1')
  fireEvent.click(await screen.findByRole('button', { name: 'Report' }))
  return { dialog: within(screen.getByRole('dialog', { name: 'Report this agent' })), sent }
}

const created = () => Response.json({}, { status: 201 })

describe('ReportButton', () => {
  it('sends the reason and the details, without an account', async () => {
    const { dialog, sent } = await openDialog(created)
    const send = dialog.getByRole('button', { name: 'Send report' })

    expect(dialog.getAllByRole('radio')).toHaveLength(5)
    expect(send).toBeDisabled()
    fireEvent.click(dialog.getByRole('radio', { name: /^Malicious or unsafe/ }))
    fireEvent.change(dialog.getByLabelText('Details (optional)'), {
      target: { value: 'Reads my keys' },
    })
    fireEvent.click(send)

    expect(await dialog.findByRole('status')).toHaveTextContent(
      'Your report on bug-hunter was sent.',
    )
    expect(sent).toEqual([
      { kind: 'agent', item_id: 'a1', reason: 'malicious', message: 'Reads my keys' },
    ])
    fireEvent.click(dialog.getByRole('button', { name: 'Close' }))
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
  })

  it('limits the details to 200 characters and counts them', async () => {
    const { dialog } = await openDialog(created)
    const details = dialog.getByLabelText('Details (optional)')

    fireEvent.change(details, { target: { value: 'abc' } })

    expect(details).toHaveAttribute('maxlength', '200')
    expect(details).toHaveAccessibleDescription('3 of 200 characters')
  })

  it('sends nothing when cancelled', async () => {
    const { dialog, sent } = await openDialog(created)

    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
    expect(sent).toEqual([])
  })

  it.each([
    ['rate_limited', 429, 'You have sent many reports.'],
    ['internal_error', 500, 'Could not send the report. Please try again.'],
  ])('keeps the form and explains a %s error', async (code, status, shown) => {
    const { dialog } = await openDialog(() =>
      Response.json({ error: { code, message: 'You have sent many reports.' } }, { status }),
    )

    fireEvent.click(dialog.getByRole('radio', { name: /^Broken/ }))
    fireEvent.click(dialog.getByRole('button', { name: 'Send report' }))

    expect(await dialog.findByRole('alert')).toHaveTextContent(shown)
    expect(dialog.getByRole('button', { name: 'Send report' })).toBeEnabled()
  })
})
