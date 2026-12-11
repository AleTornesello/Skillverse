import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { LanguageChip } from './LanguageChip'

describe('LanguageChip', () => {
  it('shows the language name with its logo', () => {
    render(<LanguageChip language="Python" />)

    const chip = screen.getByText('Python')
    const logo = chip.querySelector('svg')
    expect(logo).toHaveAttribute('aria-hidden', 'true')
    expect(logo?.querySelector('path')).toHaveAttribute('fill', 'currentColor')
  })

  it('matches GitHub language names that are not plain words', () => {
    render(<LanguageChip language="C++" />)

    expect(screen.getByText('C++').querySelector('path[fill="currentColor"]')).not.toBeNull()
  })

  it('falls back to a generic code icon for unknown languages', () => {
    render(<LanguageChip language="COBOL" />)

    const logo = screen.getByText('COBOL').querySelector('svg')
    expect(logo).toHaveAttribute('stroke', 'currentColor')
    expect(logo?.querySelectorAll('path')).toHaveLength(2)
  })
})
