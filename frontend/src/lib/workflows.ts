import type { WorkflowDetails } from '../api/catalog'

/** A trigger event as words: `pull_request` → `pull request`. */
export function triggerLabel(event: string): string {
  return event.replaceAll('_', ' ')
}

/** The triggers to show for a workflow: its events, with a schedule spelled out when known. */
export function triggerLabels(workflow: Pick<WorkflowDetails, 'triggers' | 'schedules'>): string[] {
  return (workflow.triggers ?? []).map((event) => {
    const schedules = workflow.schedules ?? []
    if (event === 'schedule' && schedules.length > 0) return `schedule: ${schedules.join(', ')}`
    return triggerLabel(event)
  })
}

/** The engine's display name; gh-aw runs a workflow with GitHub Copilot when none is set. */
export function engineLabel(engine: string | null | undefined): string {
  const names: Record<string, string> = {
    copilot: 'GitHub Copilot',
    claude: 'Claude',
    codex: 'Codex',
    gemini: 'Gemini',
    custom: 'Custom',
  }
  if (!engine) return 'GitHub Copilot (default)'
  return names[engine] ?? engine
}
