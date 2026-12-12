import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

function menuButton() {
  return screen.getByRole('button', { name: /Browse|Agents|Skills|Workflows/ })
}

describe('MobileNav', () => {
  it('opens the sections menu and closes it after navigating', async () => {
    mockApi({})
    const router = renderRoute('/stats')
    await screen.findByRole('group', { name: 'Theme' })

    expect(menuButton()).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(menuButton())
    expect(menuButton()).toHaveAttribute('aria-expanded', 'true')

    const panel = document.getElementById(menuButton().getAttribute('aria-controls') ?? '')
    expect(panel).toBeVisible()
    const skills = panel?.querySelector('a[href="/skills"]')
    if (!(skills instanceof HTMLElement)) throw new Error('Skills link not found')
    fireEvent.click(skills)

    expect(router.state.location.pathname).toBe('/skills')
    expect(await screen.findByRole('button', { name: 'Skills' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
  })

  it('closes on Escape', async () => {
    mockApi({})
    renderRoute('/stats')
    await screen.findByRole('group', { name: 'Theme' })

    fireEvent.click(menuButton())
    fireEvent.keyDown(document, { key: 'Escape' })

    expect(menuButton()).toHaveAttribute('aria-expanded', 'false')
    expect(menuButton()).toHaveFocus()
  })
})
