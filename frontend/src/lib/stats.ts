const COUNT = new Intl.NumberFormat('en')
const COMPACT = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })

/** A count with thousands separators: `12,345`. */
export function formatCount(value: number): string {
  return COUNT.format(value)
}

/** A large count kept short: `1.2M`, `48K`; small counts are shown in full. */
export function formatCompact(value: number): string {
  return value < 10_000 ? COUNT.format(value) : COMPACT.format(value)
}

/** `part` as a whole percentage of `total` (`<1%` when tiny but not zero). */
export function formatShare(part: number, total: number): string {
  if (total <= 0 || part <= 0) return '0%'
  const share = (part / total) * 100
  return share < 1 ? '<1%' : `${String(Math.round(share))}%`
}

/** `"3 items"` / `"1 item"`. */
export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${formatCount(count)} ${count === 1 ? singular : pluralForm}`
}
