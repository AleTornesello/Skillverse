import { renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import type { PageMeta } from './pageMeta'
import { usePageMeta } from './usePageMeta'

function meta(selector: string) {
  const elements = document.head.querySelectorAll<HTMLMetaElement>(`meta[${selector}]`)
  expect(elements).toHaveLength(1)
  return elements[0]?.content
}

describe('usePageMeta', () => {
  afterEach(() => {
    document.head.innerHTML = ''
  })

  it('sets the title, meta tags and canonical URL, updating them in place', () => {
    const first: PageMeta = { title: 'Agents', description: 'All agents.', path: '/agents' }
    const { rerender } = renderHook(
      (page: PageMeta) => {
        usePageMeta(page)
      },
      { initialProps: first },
    )

    rerender({ title: 'Skills', description: 'All skills.', path: '/skills' })

    const url = `${window.location.origin}/skills`
    expect(document.title).toBe('Skills | Skillverse')
    expect(meta('name="description"')).toBe('All skills.')
    expect(meta('property="og:title"')).toBe('Skills')
    expect(meta('property="og:description"')).toBe('All skills.')
    expect(meta('property="og:url"')).toBe(url)
    expect(meta('name="twitter:title"')).toBe('Skills')
    expect(meta('name="twitter:description"')).toBe('All skills.')
    const canonical = document.head.querySelectorAll<HTMLLinkElement>('link[rel="canonical"]')
    expect(canonical).toHaveLength(1)
    expect(canonical[0]?.href).toBe(url)
  })
})
