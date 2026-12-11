import { describe, expect, it } from 'vitest'

import { repository, summary } from '../test/fixtures'
import { categoryMeta, kindMeta, plainDescription, repositoryMeta } from './pageMeta'

describe('page meta', () => {
  it('describes a kind page', () => {
    expect(kindMeta('agent')).toMatchObject({ title: 'AI agents by category', path: '/agents' })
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
})
