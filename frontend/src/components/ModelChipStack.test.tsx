import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { ModelFamily } from '../api/catalog'
import { ModelChipStack } from './ModelChipStack'

function chips(...families: ModelFamily[]) {
  return families.map((family, index) => ({ key: String(index), family }))
}

describe('ModelChipStack', () => {
  it('shows every chip when there are fewer than five', () => {
    render(<ModelChipStack chips={chips('claude', 'cursor', 'opencode', 'unknown')} />)
    expect(screen.getAllByRole('img', { name: /^Made for:/ })).toHaveLength(4)
    expect(screen.queryByRole('img', { name: /more$/ })).not.toBeInTheDocument()
  })

  it('collapses five or more chips into three and a +n chip', () => {
    render(
      <ModelChipStack chips={chips('claude', 'cursor', 'opencode', 'copilot', 'unknown', 'gpt')} />,
    )
    expect(screen.getAllByRole('img', { name: /^Made for:/ })).toHaveLength(3)
    expect(screen.getByRole('img', { name: '3 more' })).toHaveTextContent('+3')
  })
})
