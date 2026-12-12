import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

describe('legal pages', () => {
  it('links both pages from the footer of every page', async () => {
    mockApi({})

    renderRoute('/stats')

    const legal = await screen.findByRole('navigation', { name: 'Legal' })
    expect(within(legal).getByRole('link', { name: 'Privacy policy' })).toHaveAttribute(
      'href',
      '/privacy',
    )
    expect(within(legal).getByRole('link', { name: 'Terms of use' })).toHaveAttribute(
      'href',
      '/terms',
    )
  })

  it('shows the privacy policy with the cookies used and how to delete an account', async () => {
    mockApi({})

    renderRoute('/privacy')

    expect(await screen.findByRole('heading', { level: 1, name: 'Privacy policy' })).toBeVisible()
    expect(screen.getByText('skillverse_session')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'your account page' })).toHaveAttribute(
      'href',
      '/account',
    )
    expect(document.title).toBe('Privacy policy | Skillverse')
  })

  it('shows the terms of use', async () => {
    mockApi({})

    renderRoute('/terms')

    expect(await screen.findByRole('heading', { level: 1, name: 'Terms of use' })).toBeVisible()
    expect(screen.getByText(/at least 14 years old/)).toBeInTheDocument()
  })

  it('asks for agreement on the sign-in page', async () => {
    mockApi({})

    renderRoute('/register')

    expect(await screen.findByText(/By continuing you agree to the/)).toBeInTheDocument()
  })
})
