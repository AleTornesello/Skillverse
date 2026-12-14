import { describe, expect, it } from 'vitest'

import { describeAge, isStale, monthsSince } from './activity'

const NOW = new Date('2026-12-10T12:00:00Z')

describe('isStale', () => {
  it('flags files not touched for more than five months', () => {
    expect(isStale('2026-07-01T00:00:00Z', NOW)).toBe(true)
  })

  it('does not flag recently touched files', () => {
    expect(isStale('2026-08-01T00:00:00Z', NOW)).toBe(false)
  })

  it('does not flag a file changed exactly five months ago', () => {
    const cutoff = new Date(NOW)
    cutoff.setMonth(cutoff.getMonth() - 5)
    expect(isStale(cutoff.toISOString(), NOW)).toBe(false)
    expect(isStale(new Date(cutoff.getTime() - 1).toISOString(), NOW)).toBe(true)
  })

  it('does not flag files whose last change is unknown', () => {
    expect(isStale(null, NOW)).toBe(false)
    expect(isStale(undefined, NOW)).toBe(false)
    expect(isStale('not a date', NOW)).toBe(false)
  })
})

describe('monthsSince and describeAge', () => {
  it('counts whole months and words the age', () => {
    expect(monthsSince('2026-03-04T00:00:00Z', NOW)).toBe(9)
    expect(describeAge(9)).toBe('9 months ago')
    expect(describeAge(1)).toBe('1 month ago')
    expect(describeAge(15)).toBe('over a year ago')
    expect(describeAge(30)).toBe('2 years ago')
  })

  it('counts a month only once its day of the month is reached', () => {
    expect(monthsSince('2026-03-10T00:00:00Z', NOW)).toBe(9)
    expect(monthsSince('2026-03-20T00:00:00Z', NOW)).toBe(8)
    expect(monthsSince('2027-01-01T00:00:00Z', NOW)).toBe(0)
  })

  it('has no age for an unknown date', () => {
    expect(monthsSince(null, NOW)).toBeUndefined()
    expect(monthsSince('not a date', NOW)).toBeUndefined()
  })

  it('words ages at the year boundaries', () => {
    expect(describeAge(11)).toBe('11 months ago')
    expect(describeAge(12)).toBe('over a year ago')
    expect(describeAge(23)).toBe('over a year ago')
    expect(describeAge(24)).toBe('2 years ago')
  })
})
