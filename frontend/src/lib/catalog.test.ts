import { describe, expect, it } from 'vitest'

import { summary } from '../test/fixtures'
import { categoryLabel, groupByCategory, kindFromPath, repositoryUrl } from './catalog'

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
