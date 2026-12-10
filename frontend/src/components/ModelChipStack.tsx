import type { ModelFamily } from '../api/catalog'
import { ModelChip } from './ModelChip'

/** From this many chips on, the stack shows only the first few and a "+n" chip. */
const COLLAPSE_AT = 5
const VISIBLE_WHEN_COLLAPSED = 3

export interface StackedChip {
  key: string
  family: ModelFamily
}

/** Icon-only model chips that overlap slightly, collapsing long lists into a "+n" chip. */
export function ModelChipStack({ chips }: Readonly<{ chips: StackedChip[] }>) {
  const collapsed = chips.length >= COLLAPSE_AT
  const visible = collapsed ? chips.slice(0, VISIBLE_WHEN_COLLAPSED) : chips
  const hidden = chips.length - visible.length
  const moreLabel = `${String(hidden)} more`
  return (
    <span className="model-chip-stack">
      {visible.map((chip) => (
        <ModelChip key={chip.key} family={chip.family} />
      ))}
      {hidden > 0 && (
        <span
          className="model-chip model-chip--icon model-chip--more"
          role="img"
          aria-label={moreLabel}
          title={moreLabel}
        >
          +{hidden}
        </span>
      )}
    </span>
  )
}
