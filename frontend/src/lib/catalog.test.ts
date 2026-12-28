import { describe, expect, it } from 'vitest'

import { summary } from '../test/fixtures'
import type { CategoryRead } from '../api/catalog'
import {
  categoryLabel,
  groupByCategory,
  kindFromPath,
  repositoryUrl,
  splitCategories,
} from './catalog'

describe('catalog helpers', () => {
  it('formats category slugs', () => {
    expect(categoryLabel('bug-hunting')).toBe('Bug hunting')
    expect(categoryLabel('qa')).toBe('QA')
    expect(categoryLabel('ci-cd-tools')).toBe('CI CD tools')
    expect(categoryLabel('-api--design-')).toBe('API design')
    expect(categoryLabel('')).toBe('')
    expect(categoryLabel('--')).toBe('--')
  })

  it('reads the kind from a listing path', () => {
    expect(kindFromPath('agents')).toBe('agent')
    expect(kindFromPath('toString')).toBeUndefined()
    expect(kindFromPath(undefined)).toBeUndefined()
  })

  it('groups items by category in order', () => {
    const items = [
      summary({ id: '1', category: 'a' }),
      summary({ id: '2', category: 'a' }),
      summary({ id: '3', category: 'b' }),
    ]

    expect(groupByCategory(items).map((g) => [g.category, g.items.length])).toEqual([
      ['a', 2],
      ['b', 1],
    ])
  })

  it('builds the project page URL of an item', () => {
    expect(repositoryUrl(summary())).toBe('/repositories/acme/tools?kind=agent&item=a1')
  })
})

describe('splitCategories', () => {
  const category = (slug: string, count: number, subcategories: string[] = []): CategoryRead => ({
    slug,
    name: slug,
    count,
    subcategories: subcategories.map((sub) => ({ slug: sub, name: sub, count: 1 })),
  })

  it('splits divided categories from the others, largest first', () => {
    const { divided, whole } = splitCategories([
      category('small', 1, ['x']),
      category('big', 9, ['x', 'general']),
      category('plain', 5),
      category('only-general', 7, ['general']),
    ])

    expect(divided.map((c) => c.slug)).toEqual(['big', 'small'])
    expect(whole.map((c) => c.slug)).toEqual(['only-general', 'plain'])
  })

  it('puts uncategorized items last, however many there are', () => {
    const { whole } = splitCategories([
      category('uncategorized', 50),
      category('first', 2),
      category('second', 1),
    ])

    expect(whole.map((c) => c.slug)).toEqual(['first', 'second', 'uncategorized'])
  })

  it('keeps the order of the others when only one is uncategorized', () => {
    const { whole } = splitCategories([
      category('b', 3),
      category('uncategorized', 1),
      category('a', 3),
    ])

    expect(whole.map((c) => c.slug)).toEqual(['b', 'a', 'uncategorized'])
  })
})
