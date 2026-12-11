import { CommandBlock } from '../../components/CommandBlock'
import type { InstallOption } from '../../lib/install'

function OptionAction({ option }: Readonly<{ option: InstallOption }>) {
  switch (option.type) {
    case 'link':
      return (
        <div className="install__links">
          {option.links.map((link) => (
            <a key={link.href} className="btn" href={link.href}>
              {link.label}
            </a>
          ))}
        </div>
      )
    case 'upload':
      return (
        <a href={option.help.href} target="_blank" rel="noreferrer noopener">
          {option.help.label}
        </a>
      )
    case 'command':
      return <CommandBlock command={option.command} label={`the ${option.app} command`} />
  }
}

/** One app the item can be added to, with its install link, upload steps or command. */
export function InstallOptionItem({ option }: Readonly<{ option: InstallOption }>) {
  return (
    <li className="install__option">
      <p className="install__app">{option.app}</p>
      <p className="install__note">{option.note}</p>
      <OptionAction option={option} />
    </li>
  )
}
