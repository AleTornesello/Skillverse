import { useId } from 'react'

import type { CatalogItemRead } from '../../api/catalog'
import { DownloadButton } from '../../components/DownloadButton'
import type { InstallOption } from '../../lib/install'
import {
  agentInstallOptions,
  CHATGPT_SKILL_UPLOAD,
  CLAUDE_SKILL_UPLOAD,
  workflowInstallOptions,
} from '../../lib/install'
import { KIND_LABELS } from '../../lib/catalog'
import { InstallOptionItem } from './InstallOptionItem'
import { SkillCommandItem } from './SkillCommandItem'

/** Download button and the ways to add the item to an app. */
export function InstallPanel({ item }: Readonly<{ item: CatalogItemRead }>) {
  const headingId = useId()
  const isSkill = item.kind === 'skill'
  const optionsByKind: Record<CatalogItemRead['kind'], () => InstallOption[]> = {
    skill: () => [CLAUDE_SKILL_UPLOAD, CHATGPT_SKILL_UPLOAD],
    agent: () => agentInstallOptions(item),
    workflow: () => workflowInstallOptions(item),
  }
  const options = optionsByKind[item.kind]()

  return (
    <section className="install" aria-labelledby={headingId}>
      <div className="install__header">
        <h3 id={headingId} className="install__title">
          Use this {KIND_LABELS[item.kind].singular.toLowerCase()}
        </h3>
        <DownloadButton kind={item.kind} id={item.id} name={item.name} />
      </div>
      {(isSkill || options.length > 0) && (
        <details className="install__details">
          <summary>
            {item.kind === 'workflow' ? 'Add it to a repository' : 'Add it to an app'}
          </summary>
          <ul className="install__options">
            {options.map((option) => (
              <InstallOptionItem key={option.id} option={option} />
            ))}
            {isSkill && <SkillCommandItem item={item} />}
          </ul>
        </details>
      )}
    </section>
  )
}
