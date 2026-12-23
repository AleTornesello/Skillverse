const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 365 * 24 * 60 * 60],
  ['month', 30 * 24 * 60 * 60],
  ['week', 7 * 24 * 60 * 60],
  ['day', 24 * 60 * 60],
  ['hour', 60 * 60],
  ['minute', 60],
]

/** A date relative to `now` in the user's locale, e.g. "3 hours ago" or "yesterday". */
export function formatRelativeTime(date: Date, now: Date = new Date(), locale?: string) {
  const format = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' })
  const seconds = (date.getTime() - now.getTime()) / 1000
  for (const [unit, size] of UNITS) {
    if (Math.abs(seconds) >= size) return format.format(Math.trunc(seconds / size), unit)
  }
  return format.format(0, 'second')
}

/** How long something took, e.g. "45s", "4m 5s" or "1h 2m". */
export function formatDuration(start: Date, end: Date): string {
  const seconds = Math.max(0, Math.round((end.getTime() - start.getTime()) / 1000))
  const minutes = Math.floor(seconds / 60)
  if (minutes < 1) return `${String(seconds)}s`
  if (minutes < 60) return `${String(minutes)}m ${String(seconds % 60)}s`
  return `${String(Math.floor(minutes / 60))}h ${String(minutes % 60)}m`
}

/** A time of day with seconds in the user's locale, e.g. "9:40:05 AM". */
export function formatTime(date: Date, locale?: string) {
  return new Intl.DateTimeFormat(locale, { timeStyle: 'medium' }).format(date)
}

/** A full date and time in the user's locale, e.g. "Dec 11, 2026, 9:40 AM". */
export function formatDateTime(date: Date, locale?: string) {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}
