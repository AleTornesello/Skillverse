import { useId, useState } from 'react'

import type { CatalogItemRead } from '../../api/catalog'
import { CommandBlock } from '../../components/CommandBlock'
import {
  defaultSkillHost,
  SKILL_HOSTS,
  type SkillHost,
  skillInstallCommand,
} from '../../lib/install'

/** The `gh skill install` command, for the coding agent the user picks. */
export function SkillCommandItem({ item }: Readonly<{ item: CatalogItemRead }>) {
  const [host, setHost] = useState<SkillHost>(defaultSkillHost(item.tool))
  const selectId = useId()
  const hostLabel = SKILL_HOSTS.find((entry) => entry.value === host)?.label ?? host

  return (
    <li className="install__option">
      <p className="install__app">Coding agents (with the GitHub CLI)</p>
      <p className="install__note">
        Run it in your project to add the skill where the agent reads it.{' '}
        <a
          href="https://cli.github.com/manual/gh_skill_install"
          target="_blank"
          rel="noreferrer noopener"
        >
          Needs gh 2.90 or later
        </a>
        .
      </p>
      <div className="install__host">
        <label htmlFor={selectId}>Agent</label>
        <select
          id={selectId}
          className="select"
          value={host}
          onChange={(event) => {
            const next = SKILL_HOSTS.find((entry) => entry.value === event.target.value)
            if (next) setHost(next.value)
          }}
        >
          {SKILL_HOSTS.map((entry) => (
            <option key={entry.value} value={entry.value}>
              {entry.label}
            </option>
          ))}
        </select>
      </div>
      <CommandBlock
        command={skillInstallCommand(item, host)}
        label={`the ${hostLabel} install command`}
      />
    </li>
  )
}
