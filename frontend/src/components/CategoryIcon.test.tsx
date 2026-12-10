import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { CategoryIcon } from './CategoryIcon'

// The fixed categories the backend assigns (backend/app/services/categories.py).
const CATEGORY_SLUGS = [
  'testing',
  'code-quality',
  'debugging',
  'security',
  'performance',
  'infrastructure',
  'frontend',
  'design',
  'backend',
  'data',
  'ai-engineering',
  'agent-workflows',
  'version-control',
  'architecture',
  'documentation',
  'writing',
  'marketing',
  'product-management',
  'research',
  'business',
  'mobile',
  'developer-tools',
  'programming-languages',
  'productivity',
  'media',
  'games',
  'science',
]

function renderIcon(slug: string): HTMLElement {
  const { container } = render(<CategoryIcon slug={slug} />)
  const icon = container.querySelector<HTMLElement>('.category-icon')
  if (icon === null) throw new Error(`no icon rendered for ${slug}`)
  return icon
}

describe('CategoryIcon', () => {
  it('gives every category its own glyph and its own color', () => {
    const hues = new Set<string>()
    const glyphs = new Set<string>()
    for (const slug of CATEGORY_SLUGS) {
      const icon = renderIcon(slug)
      expect(icon).not.toHaveAttribute('data-neutral')
      hues.add(icon.style.getPropertyValue('--category-hue'))
      glyphs.add(icon.querySelector('svg')?.innerHTML ?? '')
    }
    expect(hues.size).toBe(CATEGORY_SLUGS.length)
    expect(glyphs.size).toBe(CATEGORY_SLUGS.length)
  })

  it('draws an inline SVG hidden from assistive tech', () => {
    const icon = renderIcon('testing')
    expect(icon).toHaveAttribute('aria-hidden', 'true')
    expect(icon.querySelector('svg')).toHaveAttribute('stroke', 'currentColor')
  })

  it('falls back to a neutral glyph for unknown categories', () => {
    expect(renderIcon('something-new')).toHaveAttribute('data-neutral')
  })
})
