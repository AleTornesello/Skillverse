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

  it('tints the chip with the color of the logo', () => {
    render(<LanguageChip language="TypeScript" />)

    const chip = screen.getByText('TypeScript')
    expect(chip).toHaveClass('language-chip--tinted')
    expect(chip.style.getPropertyValue('--chip-color')).toBe('#3178c6')
  })

  it('keeps a neutral chip for languages with a black logo', () => {
    render(<LanguageChip language="Markdown" />)

    const chip = screen.getByText('Markdown')
    expect(chip.querySelector('svg')).not.toBeNull()
    expect(chip).not.toHaveClass('language-chip--tinted')
  })

  it('matches GitHub language names that are not plain words', () => {
    render(<LanguageChip language="C++" />)

    expect(screen.getByText('C++').querySelector('path[fill="currentColor"]')).not.toBeNull()
  })

  it('shows a plain chip without an icon for unknown languages', () => {
    render(<LanguageChip language="COBOL" />)

    const chip = screen.getByText('COBOL')
    expect(chip.querySelector('svg')).toBeNull()
    expect(chip).not.toHaveClass('language-chip--tinted')
  })
})
