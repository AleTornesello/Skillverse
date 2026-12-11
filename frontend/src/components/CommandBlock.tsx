import { CopyButton } from './CopyButton'

/** A shell command to copy. `label` names it for screen readers, e.g. "the Codex command". */
export function CommandBlock({ command, label }: Readonly<{ command: string; label: string }>) {
  return (
    <div className="command-block">
      <code>{command}</code>
      <CopyButton text={command} label={label} />
    </div>
  )
}
