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

  it('shows a plain chip without an icon for unknown languages', () => {
    render(<LanguageChip language="COBOL" />)

    expect(screen.getByText('COBOL').querySelector('svg')).toBeNull()
  })
})
