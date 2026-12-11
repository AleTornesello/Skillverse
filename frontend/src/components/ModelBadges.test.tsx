import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { ItemVariant } from '../api/catalog'
import { ModelBadges } from './ModelBadges'

function variant(tool: ItemVariant['tool'], family: ItemVariant['model_family']): ItemVariant {
  return { path: `${tool}/x.md`, html_url: '', tool, model_family: family, model: null }
}

describe('ModelBadges', () => {
  it('merges the tool into the chip of its own model family, keeping the model tier', () => {
    render(
      <ModelBadges
        model_families={['claude']}
        model_family="claude"
        model="haiku"
        tool="claude-code"
        variants={[]}
      />,
    )

    expect(screen.getByText('Claude Code · haiku')).toBeVisible()
    expect(screen.queryByText('Claude Code')).toBeNull()
    expect(screen.queryByText(/^Claude ·/)).toBeNull()
  })

  it('shows one GitHub Copilot chip for Copilot items', () => {
    const { container } = render(
      <ModelBadges
        model_families={['copilot']}
        model_family="copilot"
        model={null}
        tool="github-copilot"
        variants={[]}
      />,
    )

    expect(screen.getByText('GitHub Copilot')).toHaveClass('model-chip')
    expect(container.querySelectorAll('.badge')).toHaveLength(0)
  })

  it('keeps both chips when the model is not the tool’s own family', () => {
    render(
      <ModelBadges
        model_families={['gpt']}
        model_family="gpt"
        model="gpt-5"
        tool="claude-code"
        variants={[]}
      />,
    )

    expect(screen.getByText('GPT · gpt-5')).toHaveClass('model-chip')
    expect(screen.getByText('Claude Code')).toHaveClass('badge')
  })

  it('merges each variant’s tool with its own family and leaves the rest as tool chips', () => {
    render(
      <ModelBadges
        model_families={['claude', 'cursor']}
        model_family="claude"
        model={null}
        tool="claude-code"
        variants={[
          variant('claude-code', 'claude'),
          variant('cursor', 'cursor'),
          variant('windsurf', 'unknown'),
        ]}
      />,
    )

    expect(screen.getByText('Claude Code')).toHaveClass('model-chip')
    expect(screen.getByText('Cursor')).toHaveClass('model-chip')
    expect(screen.getByText('Windsurf')).toHaveClass('badge')
  })
})
