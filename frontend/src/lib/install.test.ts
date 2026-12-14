import { describe, expect, it } from 'vitest'

import { detail } from '../test/fixtures'
import {
  agentInstallOptions,
  defaultSkillHost,
  projectPath,
  rawUrl,
  shellQuote,
  skillInstallCommand,
  workflowInstallOptions,
} from './install'

describe('shellQuote', () => {
  it('leaves safe values alone and single-quotes the rest', () => {
    expect(shellQuote('acme/tools')).toBe('acme/tools')
    expect(shellQuote('my skill/SKILL.md')).toBe("'my skill/SKILL.md'")
    expect(shellQuote("it's; rm -rf ~")).toBe(`'it'\\''s; rm -rf ~'`)
  })
})

describe('skillInstallCommand', () => {
  it('pins the indexed commit and allows hidden folders when the path has one', () => {
    const item = {
      repo_full_name: 'acme/tools',
      path: '.claude/skills/pdf/SKILL.md',
      commit_sha: 'abc',
    }

    expect(skillInstallCommand(item, 'cursor')).toBe(
      'gh skill install acme/tools .claude/skills/pdf/SKILL.md --pin abc --agent cursor --allow-hidden-dirs',
    )
  })

  it('omits the hidden folder flag for regular paths', () => {
    const item = { repo_full_name: 'acme/tools', path: 'skills/pdf/SKILL.md', commit_sha: 'abc' }

    expect(skillInstallCommand(item, 'codex')).not.toContain('--allow-hidden-dirs')
  })
})

describe('defaultSkillHost', () => {
  it('matches the tool the item was written for, else Claude Code', () => {
    expect(defaultSkillHost('gemini-cli')).toBe('gemini-cli')
    expect(defaultSkillHost('unknown')).toBe('claude-code')
    expect(defaultSkillHost('windsurf')).toBe('claude-code')
  })
})

describe('projectPath', () => {
  it('keeps the path from the tool folder on', () => {
    expect(projectPath('plugins/x/.claude/agents/a.md')).toBe('.claude/agents/a.md')
    expect(projectPath('agents/a.md')).toBeNull()
    // Only folders count: a file named like a tool folder is not one.
    expect(projectPath('docs/.github')).toBeNull()
  })
})

describe('rawUrl', () => {
  it('encodes each path segment', () => {
    expect(rawUrl('acme/tools', 'abc', 'a b/c#.md')).toBe(
      'https://raw.githubusercontent.com/acme/tools/abc/a%20b/c%23.md',
    )
  })
})

describe('agentInstallOptions', () => {
  it('offers a VS Code install link only for Copilot agent files', () => {
    const item = detail({
      commit_sha: 'abc',
      variants: [
        {
          path: '.claude/agents/bug-hunter.md',
          html_url: '',
          tool: 'claude-code',
          model_family: 'claude',
          model: null,
        },
        {
          path: '.github/agents/bug-hunter.agent.md',
          html_url: '',
          tool: 'github-copilot',
          model_family: 'copilot',
          model: null,
        },
      ],
    })

    const options = agentInstallOptions(item)

    const raw = (path: string) => `https://raw.githubusercontent.com/acme/tools/abc/${path}`
    const copilotUrl = encodeURIComponent(raw('.github/agents/bug-hunter.agent.md'))
    const note = 'Run it in your project folder to save the agent where the tool reads it.'
    expect(options).toEqual([
      {
        type: 'link',
        id: 'vscode',
        app: 'VS Code (GitHub Copilot)',
        note: 'Opens VS Code and asks before adding the agent.',
        links: [
          { label: 'Install in VS Code', href: `vscode:chat-agent/install?url=${copilotUrl}` },
          {
            label: 'VS Code Insiders',
            href: `vscode-insiders:chat-agent/install?url=${copilotUrl}`,
          },
        ],
      },
      {
        type: 'command',
        id: 'file:.claude/agents/bug-hunter.md',
        app: 'Claude Code',
        note,
        command: `curl -fsSL --create-dirs -o .claude/agents/bug-hunter.md ${raw('.claude/agents/bug-hunter.md')}`,
      },
      {
        type: 'command',
        id: 'file:.github/agents/bug-hunter.agent.md',
        app: 'GitHub Copilot',
        note,
        command: `curl -fsSL --create-dirs -o .github/agents/bug-hunter.agent.md ${raw('.github/agents/bug-hunter.agent.md')}`,
      },
    ])
  })

  it('falls back to the item path when it has no variants', () => {
    const item = detail({ path: '.claude/agents/x.md', tool: 'claude-code', variants: [] })

    expect(agentInstallOptions(item).map((option) => option.id)).toEqual([
      'file:.claude/agents/x.md',
    ])
  })

  it('offers one command per project path and names unknown tools "Other tools"', () => {
    const variant = { html_url: '', model_family: 'unknown', model: null } as const
    const item = detail({
      variants: [
        { ...variant, path: 'a/.windsurf/agents/x.md', tool: 'unknown' },
        { ...variant, path: 'b/.windsurf/agents/x.md', tool: 'unknown' },
      ],
    })

    expect(agentInstallOptions(item).map((option) => [option.id, option.app])).toEqual([
      ['file:.windsurf/agents/x.md', 'Other tools'],
    ])
  })

  it('offers nothing for a file outside any tool folder', () => {
    expect(agentInstallOptions(detail({ path: 'docs/agents/x.md', tool: 'unknown' }))).toEqual([])
  })
})

describe('workflowInstallOptions', () => {
  it('adds the workflow with gh aw, pinned to the indexed commit', () => {
    const options = workflowInstallOptions({
      repo_full_name: 'acme/tools',
      path: '.github/workflows/issue-triage.md',
      commit_sha: 'abc',
      html_url: 'https://github.com/acme/tools/blob/abc/.github/workflows/issue-triage.md',
    })

    expect(options).toEqual([
      {
        type: 'command',
        id: 'gh-aw-add',
        app: 'GitHub CLI (gh aw)',
        note:
          'Run it in your repository to add the workflow and compile it. Needs the extension: ' +
          'gh extension install github/gh-aw.',
        command: 'gh aw add acme/tools/.github/workflows/issue-triage.md@abc',
      },
      {
        type: 'command',
        id: 'gh-aw-wizard',
        app: 'Guided setup',
        note: 'Asks for the AI engine and its secret, then adds the workflow in a pull request.',
        command:
          'gh aw add-wizard https://github.com/acme/tools/blob/abc/.github/workflows/issue-triage.md',
      },
    ])
  })
})
