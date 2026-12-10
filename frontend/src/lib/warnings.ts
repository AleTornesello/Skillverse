import type { CatalogItemSummary } from '../api/catalog'
import { isStale } from './activity'

/** Something about an item the user should check before using it. */
export type ItemWarning = 'outdated'

/** Every warning that applies to an item. New kinds of warning are added here, so places that
 * only signal "this item has warnings" (like the side list) pick them up automatically. */
export function itemWarnings(
  item: Pick<CatalogItemSummary, 'last_activity_at'>,
  now: Date = new Date(),
): ItemWarning[] {
  const warnings: ItemWarning[] = []
  if (isStale(item.last_activity_at, now)) warnings.push('outdated')
  return warnings
}
