import type { CatalogItemSummary, Tool } from '../api/catalog'
import { TOOL_LABELS, TOOL_MODEL_FAMILY } from '../lib/catalog'
import { ModelChip } from './ModelChip'

type ModelBadgesProps = Pick<
  CatalogItemSummary,
  'model_families' | 'model_family' | 'model' | 'variants' | 'tool'
>

/**
 * The model families an item is made for, as chips, followed by the tools it ships for. A tool
 * whose own family is already shown merges into that family's chip, which then carries the tool's
 * name, so "Claude" and "Claude Code" become one "Claude Code" chip with the Claude logo.
 */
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
  const mergedTool = new Map(
    tools.flatMap((t) => {
      const family = TOOL_MODEL_FAMILY[t]
      return family && model_families.includes(family) ? [[family, t] as const] : []
    }),
  )
  const merged = new Set(mergedTool.values())
  return (
    <span className="badges">
      {model_families.map((family) => {
        const ownTool = mergedTool.get(family)
        return (
          <ModelChip
            key={family}
            family={family}
            model={family === model_family ? model : null}
            label={ownTool && TOOL_LABELS[ownTool]}
            labelled
          />
        )
      })}
      {tools
        .filter((t) => !merged.has(t))
        .map((t) => (
          <span key={t} className="badge">
            {TOOL_LABELS[t]}
          </span>
        ))}
    </span>
  )
}
