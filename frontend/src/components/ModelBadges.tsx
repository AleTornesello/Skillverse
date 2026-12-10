import type { CatalogItemSummary } from '../api/catalog'
import { MODEL_FAMILY_LABELS, TOOL_LABELS } from '../lib/catalog'

type ModelBadgesProps = Pick<CatalogItemSummary, 'model_family' | 'model' | 'tool'>

/** Shows which AI model family (and tool) an item is made for. */
export function ModelBadges({ model_family, model, tool }: Readonly<ModelBadgesProps>) {
  const modelTitle = model ? `Model: ${model}` : undefined
  return (
    <span className="badges">
      <span
        className="badge badge--accent badge--model"
        data-family={model_family}
        title={modelTitle}
      >
        {MODEL_FAMILY_LABELS[model_family]}
        {model && model_family !== 'unknown' ? ` · ${model}` : ''}
      </span>
      {tool !== 'unknown' && <span className="badge">{TOOL_LABELS[tool]}</span>}
    </span>
  )
}
