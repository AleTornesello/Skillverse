/** A file not touched on GitHub for more than this many months is flagged as possibly outdated. */
export const STALE_AFTER_MONTHS = 5

function parse(value: string | null | undefined): Date | undefined {
  if (!value) return undefined
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? undefined : date
}

/** Whether the last change is more than `STALE_AFTER_MONTHS` months before `now`.
 * Unknown dates (not fetched yet) are never stale. */
export function isStale(lastActivityAt: string | null | undefined, now: Date = new Date()) {
  const date = parse(lastActivityAt)
  if (date === undefined) return false
  const cutoff = new Date(now)
  cutoff.setMonth(cutoff.getMonth() - STALE_AFTER_MONTHS)
  return date < cutoff
}

const DATE_FORMAT = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** A date for display, e.g. "Mar 4, 2026"; `undefined` when unknown. */
export function formatActivityDate(lastActivityAt: string | null | undefined) {
  const date = parse(lastActivityAt)
  return date && DATE_FORMAT.format(date)
}
