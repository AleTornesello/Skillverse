import { describe, expect, it } from 'vitest'

import { nearestIndex, niceTicks } from './chart'

describe('niceTicks', () => {
  it('ends at a round number at or above the maximum', () => {
    expect(niceTicks(48_210)).toEqual([0, 20_000, 40_000, 60_000])
    expect(niceTicks(7)).toEqual([0, 2, 4, 6, 8])
    expect(niceTicks(100)).toEqual([0, 25, 50, 75, 100])
    expect(niceTicks(0.3)).toEqual([0, 0.1, 0.2, 0.3])
  })

  it('has a single tick for an empty range', () => {
    expect(niceTicks(0)).toEqual([0])
  })
})

describe('nearestIndex', () => {
  it('maps a horizontal position to the nearest point', () => {
    expect(nearestIndex(0, 5)).toBe(0)
    expect(nearestIndex(0.6, 5)).toBe(2)
    expect(nearestIndex(1.4, 5)).toBe(4)
    expect(nearestIndex(0.5, 1)).toBe(0)
    expect(nearestIndex(0.5, 0)).toBe(0)
  })
})
