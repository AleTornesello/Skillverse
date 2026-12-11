import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ModelChip } from './ModelChip'

describe('ModelChip', () => {
  it('shows the Copilot logo for GitHub Copilot items', () => {
    render(<ModelChip family="copilot" />)

    const chip = screen.getByRole('img', { name: 'Made for: Copilot' })
    expect(chip).toHaveAttribute('data-family', 'copilot')
    expect(chip.querySelector('svg')).not.toBeNull()
  })

  it('leaves out a model that only repeats the family', () => {
    render(<ModelChip family="claude" model="claude" />)

    expect(screen.getByRole('img', { name: 'Made for: Claude' })).toBeInTheDocument()
  })

  it('shows the Cursor logo for Cursor items', () => {
    render(<ModelChip family="cursor" />)

    expect(
      screen.getByRole('img', { name: 'Made for: Cursor' }).querySelector('svg'),
    ).not.toBeNull()
  })

  it('shows the letters OC for opencode items', () => {
    render(<ModelChip family="opencode" />)

    expect(screen.getByRole('img', { name: 'Made for: opencode' })).toHaveTextContent('OC')
  })

  it('shows the letter Q for Qoder items', () => {
    render(<ModelChip family="qoder" />)

    expect(screen.getByRole('img', { name: 'Made for: Qoder' })).toHaveTextContent('Q')
  })

  it('shows the letters AG for Antigravity items', () => {
    render(<ModelChip family="antigravity" />)

    expect(screen.getByRole('img', { name: 'Made for: Antigravity' })).toHaveTextContent('AG')
  })

  it('shows the family name when labelled', () => {
    render(<ModelChip family="copilot" model="gpt-4.1" labelled />)

    expect(screen.getByText('Copilot · gpt-4.1')).toBeVisible()
  })
})
