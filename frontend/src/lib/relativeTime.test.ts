import { describe, expect, it } from 'vitest'

import { formatDateTime, formatRelativeTime } from './relativeTime'

const NOW = new Date('2026-12-11T12:00:00Z')

function ago(seconds: number) {
  return new Date(NOW.getTime() - seconds * 1000)
}

describe('formatRelativeTime', () => {
  it.each([
    [10, 'now'],
    [59, 'now'],
    [60, '1 minute ago'],
    [60 * 60, '1 hour ago'],
    [5 * 60, '5 minutes ago'],
    [3 * 60 * 60, '3 hours ago'],
    [26 * 60 * 60, 'yesterday'],
    [3 * 24 * 60 * 60, '3 days ago'],
    [10 * 24 * 60 * 60, 'last week'],
    [70 * 24 * 60 * 60, '2 months ago'],
    [400 * 24 * 60 * 60, 'last year'],
  ])('describes %i seconds ago as "%s"', (seconds, expected) => {
    expect(formatRelativeTime(ago(seconds), NOW, 'en')).toBe(expected)
  })

  it('follows the locale', () => {
    expect(formatRelativeTime(ago(3 * 60 * 60), NOW, 'it')).toBe('3 ore fa')
  })
})

describe('formatDateTime', () => {
  it('shows the date and time', () => {
    expect(formatDateTime(NOW, 'en')).toMatch(/Dec 11, 2026/)
  })
})
