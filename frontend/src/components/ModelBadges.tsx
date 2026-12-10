import type { CatalogItemSummary, Tool } from '../api/catalog'
import { TOOL_LABELS } from '../lib/catalog'
import { ModelChip } from './ModelChip'

type ModelBadgesProps = Pick<
  CatalogItemSummary,
  'model_families' | 'model_family' | 'model' | 'variants' | 'tool'
>

/** The model families an item is made for, as chips, followed by the tools it ships for. */
export function ModelBadges({
  model_families,
  model_family,
  model,
  variants,
  tool,
}: Readonly<ModelBadgesProps>) {
  const tools = [...new Set<Tool>(variants.length ? variants.map((v) => v.tool) : [tool])].filter(
    (t) => t !== 'unknown',
  )
  return (
    <span className="badges">
      {model_families.map((family) => (
        <ModelChip
          key={family}
          family={family}
          model={family === model_family ? model : null}
          labelled
        />
      ))}
      {tools.map((t) => (
        <span key={t} className="badge">
          {TOOL_LABELS[t]}
        </span>
      ))}
    </span>
  )
}
