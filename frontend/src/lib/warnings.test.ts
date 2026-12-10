import { describe, expect, it } from 'vitest'

import { itemWarnings } from './warnings'

const NOW = new Date('2026-12-10T12:00:00Z')

describe('itemWarnings', () => {
  it('lists outdated items', () => {
    expect(itemWarnings({ last_activity_at: '2026-01-01T00:00:00Z' }, NOW)).toEqual(['outdated'])
  })

  it('has no warnings for a recent or unknown date', () => {
    expect(itemWarnings({ last_activity_at: '2026-12-01T00:00:00Z' }, NOW)).toEqual([])
    expect(itemWarnings({ last_activity_at: null }, NOW)).toEqual([])
  })
})
