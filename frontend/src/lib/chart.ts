/** Evenly spaced axis ticks from 0 to a round number at or above `max` (about `count` steps). */
export function niceTicks(max: number, count = 4): number[] {
  if (max <= 0) return [0]
  const rough = max / count
  const magnitude = 10 ** Math.floor(Math.log10(rough))
  const step = ([1, 2, 2.5, 5, 10].find((m) => m * magnitude >= rough) ?? 10) * magnitude
  const ticks: number[] = []
  // The first tick at or above `max` is the last one.
  for (let value = 0; value - step < max; value += step) {
    ticks.push(Math.round(value * 1e6) / 1e6)
  }
  return ticks
}

/** The index of the point nearest to `fraction` (0 = first, 1 = last) of `length` points. */
export function nearestIndex(fraction: number, length: number): number {
  // Stryker disable next-line EqualityOperator: one point maps to index 0 either way
  if (length <= 1) return 0
  const clamped = Math.min(1, Math.max(0, fraction))
  return Math.round(clamped * (length - 1))
}
