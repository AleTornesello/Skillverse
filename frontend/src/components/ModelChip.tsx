import type { ModelFamily } from '../api/catalog'
import { MODEL_FAMILY_LABELS } from '../lib/catalog'
import { MODEL_LOGO_PATHS, MODEL_MONOGRAMS } from '../lib/modelLogos'

function ModelLogo({ family }: Readonly<{ family: ModelFamily }>) {
  const path = MODEL_LOGO_PATHS[family]
  if (path) {
    return (
      <svg className="model-chip__logo" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <path d={path} fill="currentColor" />
      </svg>
    )
  }
  return (
    <span className="model-chip__logo model-chip__logo--monogram" aria-hidden="true">
      {MODEL_MONOGRAMS[family] ?? '?'}
    </span>
  )
}

interface ModelChipProps {
  family: ModelFamily
  /** Show the family name next to the logo; otherwise the chip is the logo alone. */
  labelled?: boolean
  model?: string | null
  /** Name to show instead of the family's, such as the tool the chip stands for too. */
  label?: string
}

/** A colored chip with the logo of the AI model family an item is made for. */
export function ModelChip({ family, labelled = false, model, label }: Readonly<ModelChipProps>) {
  const name = label ?? MODEL_FAMILY_LABELS[family]
  // A model that only repeats the family (a workflow's `engine: claude`) adds nothing.
  const redundant = model?.toLowerCase() === MODEL_FAMILY_LABELS[family].toLowerCase()
  const description = model && !redundant && family !== 'unknown' ? `${name} · ${model}` : name
  if (!labelled) {
    return (
      <span
        className="model-chip model-chip--icon"
        data-family={family}
        role="img"
        aria-label={`Made for: ${description}`}
        title={description}
      >
        <ModelLogo family={family} />
      </span>
    )
  }
  return (
    <span className="model-chip" data-family={family} title={description}>
      <ModelLogo family={family} />
      {description}
    </span>
  )
}
