import { describe, expect, it } from 'vitest'

import { engineLabel, triggerLabels } from './workflows'

describe('workflow labels', () => {
  it('spells out triggers and schedules', () => {
    expect(
      triggerLabels({ triggers: ['pull_request', 'schedule'], schedules: ['0 9 * * 1'] }),
    ).toEqual(['pull request', 'schedule: 0 9 * * 1'])
    expect(triggerLabels({ triggers: ['schedule'], schedules: [] })).toEqual(['schedule'])
  })

  it('names the engine, Copilot when none is set', () => {
    expect(engineLabel('claude')).toBe('Claude')
    expect(engineLabel(null)).toBe('GitHub Copilot (default)')
    expect(engineLabel('my-engine')).toBe('my-engine')
  })
})
