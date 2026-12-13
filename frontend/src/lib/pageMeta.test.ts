import { describe, expect, it } from 'vitest'

import { repository, summary } from '../test/fixtures'
import { categoryMeta, kindMeta, plainDescription, repositoryMeta } from './pageMeta'

describe('page meta', () => {
  it('describes a kind page', () => {
    expect(kindMeta('agent')).toEqual({
      title: 'AI agents by category',
      description:
        'Browse open-source AI agents published on GitHub, grouped by category. ' +
        'Find the right agent for Claude Code, Copilot, Cursor and more.',
      path: '/agents',
    })
  })

  it('describes a category page, with its size when known', () => {
    expect(categoryMeta('skill', 'qa', 1)).toEqual({
      title: 'QA skills',
      description: 'Browse 1 skill for QA published on GitHub, on Skillverse.',
      path: '/skills/categories/qa',
    })
    expect(categoryMeta('agent', 'bug-hunting').description).toBe(
      'Browse agents for Bug hunting published on GitHub, on Skillverse.',
    )
  })

  it('describes a project page', () => {
    expect(repositoryMeta(repository, undefined)).toEqual({
      title: 'acme/tools',
      description: 'Handy agents · 2 agents from acme/tools, on Skillverse.',
      path: '/repositories/acme/tools',
    })
  })

  it('describes the workflows of a project and their kind page', () => {
    const withWorkflows = { ...repository, skills_count: 1, workflows_count: 3 }

    expect(repositoryMeta(withWorkflows, undefined).description).toBe(
      'Handy agents · 2 agents, 1 skill and 3 agentic workflows from acme/tools, on Skillverse.',
    )
    expect(kindMeta('workflow')).toMatchObject({
      title: 'AI agentic workflows by category',
      path: '/workflows',
    })
    expect(kindMeta('workflow').description).toContain('GitHub Actions')
  })

  it('joins two kinds with "and" and falls back when a project has none', () => {
    expect(repositoryMeta({ ...repository, skills_count: 1 }, undefined).description).toBe(
      'Handy agents · 2 agents and 1 skill from acme/tools, on Skillverse.',
    )
    expect(repositoryMeta({ ...repository, agents_count: 0 }, undefined).description).toBe(
      'Handy agents · AI agents and skills from acme/tools, on Skillverse.',
    )
  })

  it('leaves out a missing or blank project description', () => {
    const summaryOnly = '2 agents from acme/tools, on Skillverse.'
    expect(repositoryMeta({ ...repository, description: null }, undefined).description).toBe(
      summaryOnly,
    )
    expect(repositoryMeta({ ...repository, description: '  ' }, undefined).description).toBe(
      summaryOnly,
    )
  })

  it('describes an item without a description by its name', () => {
    expect(repositoryMeta(repository, summary({ description: '' })).description).toBe(
      'Agent bug-hunter from acme/tools, on Skillverse.',
    )
  })

  it('describes the item a link points to', () => {
    expect(repositoryMeta(repository, summary())).toEqual({
      title: 'bug-hunter · agent in acme/tools',
      description: 'Finds bugs in pull requests.',
      path: '/repositories/acme/tools?kind=agent&item=a1',
    })
  })

  it('cuts long descriptions at a word', () => {
    const text = plainDescription('word '.repeat(60))

    expect(text.length).toBeLessThanOrEqual(160)
    expect(text.endsWith('word…')).toBe(true)
  })

  it('keeps short text whole, on one line', () => {
    expect(plainDescription('  Finds\n\n bugs  ')).toBe('Finds bugs')
    const full = 'a'.repeat(160)
    expect(plainDescription(full)).toBe(full)
  })

  it('cuts after the last whole word that fits, without trailing punctuation', () => {
    // 155 letters then " bbb": 159 characters, so "bbb" may have been cut and is dropped.
    expect(plainDescription(`${'a'.repeat(155)} bbb cc`)).toBe(`${'a'.repeat(155)}…`)
    expect(plainDescription(`${'a'.repeat(140)}, b.. ${'c'.repeat(30)}`)).toBe(
      `${'a'.repeat(140)}, b…`,
    )
    expect(plainDescription(`x ${'a'.repeat(200)}`)).toBe('x…')
  })

  it('cuts a single long word at the limit', () => {
    expect(plainDescription('a'.repeat(200))).toBe(`${'a'.repeat(159)}…`)
  })
})
