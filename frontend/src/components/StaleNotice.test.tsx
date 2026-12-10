import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StaleNotice } from './StaleNotice'

const OLD = '2020-03-04T12:00:00Z'

describe('StaleNotice', () => {
  it('shows only "Outdated" on a card when the file is old', () => {
    render(<StaleNotice lastActivityAt={OLD} variant="badge" />)

    expect(screen.getByText('Outdated')).toBeInTheDocument()
    expect(screen.queryByText(/2020/)).not.toBeInTheDocument()
  })

  it('explains on the detail page when the file was last updated', () => {
    render(<StaleNotice lastActivityAt={OLD} variant="banner" />)

    const note = screen.getByRole('note', { name: /Outdated/ })
    expect(note).toHaveTextContent(/2020/)
    expect(note).toHaveTextContent(/years ago/)
    expect(note).toHaveTextContent(/more than 5 months/)
  })

  it('renders nothing for a recent or unknown date', () => {
    const recent = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString()
    const { container } = render(
      <>
        <StaleNotice lastActivityAt={recent} variant="badge" />
        <StaleNotice lastActivityAt={null} variant="banner" />
      </>,
    )

    expect(container).toBeEmptyDOMElement()
  })
})
