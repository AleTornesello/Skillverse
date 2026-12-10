import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StaleNotice } from './StaleNotice'

const OLD = '2020-03-04T12:00:00Z'

describe('StaleNotice', () => {
  it('warns on a card when the file is old', () => {
    render(<StaleNotice lastActivityAt={OLD} variant="badge" />)

    expect(screen.getByText(/Not updated since/)).toHaveTextContent(/2020/)
  })

  it('explains on the detail page that the file may be outdated', () => {
    render(<StaleNotice lastActivityAt={OLD} variant="banner" />)

    expect(screen.getByRole('note')).toHaveTextContent(/more than 5 months ago/)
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
