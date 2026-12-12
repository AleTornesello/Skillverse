import type { CatalogItemRead, ItemVariant, Tool } from '../api/catalog'
import { TOOL_LABELS } from './catalog'

/**
 * Ways to add an item to an app. Only real install paths are listed: an app gets a link only
 * where it ships one (VS Code's `vscode:chat-agent/install`), otherwise upload steps or a
 * command to copy. Claude, ChatGPT and Cursor have no install link for skills or agents.
 */
export type InstallOption =
  | {
      type: 'link'
      id: string
      app: string
      note: string
      links: { label: string; href: string }[]
    }
  | { type: 'upload'; id: string; app: string; note: string; help: { label: string; href: string } }
  | { type: 'command'; id: string; app: string; note: string; command: string }

/** Hosts `gh skill install --agent` accepts, for the tools Skillverse indexes. */
export const SKILL_HOSTS = [
  { value: 'claude-code', label: 'Claude Code' },
  { value: 'github-copilot', label: 'GitHub Copilot' },
  { value: 'cursor', label: 'Cursor' },
  { value: 'codex', label: 'Codex' },
  { value: 'gemini-cli', label: 'Gemini CLI' },
  { value: 'antigravity', label: 'Antigravity' },
  { value: 'opencode', label: 'opencode' },
  { value: 'qoder', label: 'Qoder' },
] as const

export type SkillHost = (typeof SKILL_HOSTS)[number]['value']

/** The `gh skill install` host matching the tool an item was written for. */
export function defaultSkillHost(tool: Tool): SkillHost {
  return SKILL_HOSTS.find((host) => host.value === tool)?.value ?? 'claude-code'
}

// Folders tools read definitions from, mirroring the indexer's tool detection.
const TOOL_FOLDERS = new Set([
  '.claude',
  '.codex',
  '.gemini',
  '.github',
  '.cursor',
  '.opencode',
  '.qoder',
  '.agent',
  '.antigravity',
  'antigravity',
  '.windsurf',
])

/** Quotes `value` for a POSIX shell when it holds anything but safe characters. */
export function shellQuote(value: string): string {
  if (/^[\w./@:=+-]+$/.test(value)) return value
  return `'${value.replaceAll("'", `'\\''`)}'`
}

/** The file's raw URL on GitHub at a commit. */
export function rawUrl(repoFullName: string, commitSha: string, path: string): string {
  const encoded = path.split('/').map(encodeURIComponent).join('/')
  return `https://raw.githubusercontent.com/${repoFullName}/${commitSha}/${encoded}`
}

export function skillInstallCommand(
  item: Pick<CatalogItemRead, 'repo_full_name' | 'path' | 'commit_sha'>,
  host: SkillHost,
): string {
  const parts = [
    'gh skill install',
    shellQuote(item.repo_full_name),
    shellQuote(item.path),
    `--pin ${shellQuote(item.commit_sha)}`,
    `--agent ${host}`,
  ]
  // `gh skill` skips hidden folders such as `.claude/skills/` unless told otherwise.
  if (item.path.split('/').some((part) => part.startsWith('.'))) parts.push('--allow-hidden-dirs')
  return parts.join(' ')
}

/** Where the file goes in a project: its path from the tool's folder, e.g. `.claude/agents/x.md`. */
export function projectPath(path: string): string | null {
  const parts = path.split('/')
  const start = parts.slice(0, -1).findIndex((part) => TOOL_FOLDERS.has(part.toLowerCase()))
  return start === -1 ? null : parts.slice(start).join('/')
}

function agentVariants(item: CatalogItemRead): Pick<ItemVariant, 'path' | 'tool'>[] {
  return item.variants.length > 0 ? item.variants : [{ path: item.path, tool: item.tool }]
}

export function agentInstallOptions(item: CatalogItemRead): InstallOption[] {
  const variants = agentVariants(item)
  const options: InstallOption[] = []

  const copilot = variants.find((variant) => variant.path.toLowerCase().endsWith('.agent.md'))
  if (copilot) {
    const url = encodeURIComponent(rawUrl(item.repo_full_name, item.commit_sha, copilot.path))
    options.push({
      type: 'link',
      id: 'vscode',
      app: 'VS Code (GitHub Copilot)',
      note: 'Opens VS Code and asks before adding the agent.',
      links: [
        { label: 'Install in VS Code', href: `vscode:chat-agent/install?url=${url}` },
        { label: 'VS Code Insiders', href: `vscode-insiders:chat-agent/install?url=${url}` },
      ],
    })
  }

  const seen = new Set<string>()
  for (const variant of variants) {
    const target = projectPath(variant.path)
    if (target === null || seen.has(target)) continue
    seen.add(target)
    const source = rawUrl(item.repo_full_name, item.commit_sha, variant.path)
    options.push({
      type: 'command',
      id: `file:${target}`,
      app: variant.tool === 'unknown' ? 'Other tools' : TOOL_LABELS[variant.tool],
      note: 'Run it in your project folder to save the agent where the tool reads it.',
      command: `curl -fsSL --create-dirs -o ${shellQuote(target)} ${shellQuote(source)}`,
    })
  }
  return options
}

/**
 * `gh aw` commands that add a GitHub Agentic Workflow to the current repository, pinned to the
 * indexed commit. `gh aw add` also compiles the workflow's `.lock.yml`; the wizard sets up the
 * engine's secret and opens a pull request.
 */
export function workflowInstallOptions(
  item: Pick<CatalogItemRead, 'repo_full_name' | 'path' | 'commit_sha' | 'html_url'>,
): InstallOption[] {
  const reference = `${item.repo_full_name}/${item.path}@${item.commit_sha}`
  return [
    {
      type: 'command',
      id: 'gh-aw-add',
      app: 'GitHub CLI (gh aw)',
      note:
        'Run it in your repository to add the workflow and compile it. Needs the extension: ' +
        'gh extension install github/gh-aw.',
      command: `gh aw add ${shellQuote(reference)}`,
    },
    {
      type: 'command',
      id: 'gh-aw-wizard',
      app: 'Guided setup',
      note: 'Asks for the AI engine and its secret, then adds the workflow in a pull request.',
      command: `gh aw add-wizard ${shellQuote(item.html_url)}`,
    },
  ]
}

export const CLAUDE_SKILL_UPLOAD: InstallOption = {
  type: 'upload',
  id: 'claude',
  app: 'Claude (desktop and web)',
  note: 'Download the zip, then in Claude open Plugins, choose Add › Upload plugin and pick the zip.',
  help: {
    label: 'How to upload skills to Claude',
    href: 'https://support.claude.com/en/articles/12512180-use-skills-in-claude',
  },
}

export const CHATGPT_SKILL_UPLOAD: InstallOption = {
  type: 'upload',
  id: 'chatgpt',
  app: 'ChatGPT',
  note: 'Download the zip and upload it as a skill, where your ChatGPT workspace has skills on.',
  help: {
    label: 'How to add skills to ChatGPT',
    href: 'https://help.openai.com/en/articles/20001066-skills-in-chatgpt',
  },
}
