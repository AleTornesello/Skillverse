import { describe, expect, it } from 'vitest'

import { formatCompact, formatCount, formatShare, plural } from './stats'

describe('stats formatting', () => {
  it('separates thousands', () => {
    expect(formatCount(12345)).toBe('12,345')
  })

  it('keeps large counts short', () => {
    expect(formatCompact(9999)).toBe('9,999')
    expect(formatCompact(10_000)).toBe('10K')
    expect(formatCompact(48_200)).toBe('48.2K')
    expect(formatCompact(1_250_000)).toBe('1.3M')
  })

  it('rounds shares and flags tiny ones', () => {
    expect(formatShare(1, 3)).toBe('33%')
    expect(formatShare(1, 1000)).toBe('<1%')
    expect(formatShare(1, 100)).toBe('1%')
    expect(formatShare(0, 10)).toBe('0%')
    expect(formatShare(5, 0)).toBe('0%')
  })

  it('pluralizes', () => {
    expect(plural(1, 'item')).toBe('1 item')
    expect(plural(2000, 'repository', 'repositories')).toBe('2,000 repositories')
  })
})
