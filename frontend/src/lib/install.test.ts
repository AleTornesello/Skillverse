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

    const raw = encodeURIComponent(
      'https://raw.githubusercontent.com/acme/tools/abc/.github/agents/bug-hunter.agent.md',
    )
    expect(options[0]).toMatchObject({
      type: 'link',
      links: [
        { href: `vscode:chat-agent/install?url=${raw}` },
        { href: `vscode-insiders:chat-agent/install?url=${raw}` },
      ],
    })
    expect(options.slice(1).map((option) => option.app)).toEqual(['Claude Code', 'GitHub Copilot'])
    expect(options[1]).toMatchObject({
      type: 'command',
      command:
        'curl -fsSL --create-dirs -o .claude/agents/bug-hunter.md https://raw.githubusercontent.com/acme/tools/abc/.claude/agents/bug-hunter.md',
    })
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

    expect(options.map((option) => (option.type === 'command' ? option.command : ''))).toEqual([
      'gh aw add acme/tools/.github/workflows/issue-triage.md@abc',
      'gh aw add-wizard https://github.com/acme/tools/blob/abc/.github/workflows/issue-triage.md',
    ])
  })
})
