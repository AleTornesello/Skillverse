import type { WorkflowDetails } from '../api/catalog'
import { triggerLabels } from '../lib/workflows'

const MAX_SHOWN = 3

/** What starts an agentic workflow, as a few badges on its card. */
export function WorkflowTriggerBadges({ workflow }: Readonly<{ workflow: WorkflowDetails }>) {
  const labels = triggerLabels(workflow)
  if (labels.length === 0) return null
  const hidden = labels.length - MAX_SHOWN
  return (
    <span className="badges">
      <span className="visually-hidden">Runs on:</span>
      {labels.slice(0, MAX_SHOWN).map((label) => (
        <span key={label} className="badge badge--trigger">
          {label}
        </span>
      ))}
      {hidden > 0 && <span className="badge badge--trigger">+{hidden}</span>}
    </span>
  )
}
