import { describe, expect, it } from 'vitest'

import { isStale } from './activity'

const NOW = new Date('2026-12-10T12:00:00Z')

describe('isStale', () => {
  it('flags files not touched for more than five months', () => {
    expect(isStale('2026-07-01T00:00:00Z', NOW)).toBe(true)
  })

  it('does not flag recently touched files', () => {
    expect(isStale('2026-08-01T00:00:00Z', NOW)).toBe(false)
  })

  it('does not flag files whose last change is unknown', () => {
    expect(isStale(null, NOW)).toBe(false)
    expect(isStale(undefined, NOW)).toBe(false)
    expect(isStale('not a date', NOW)).toBe(false)
  })
})
