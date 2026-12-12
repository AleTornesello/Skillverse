import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'
import { ADA } from './LoginPage.test'

const anonymous = () =>
  Response.json({ error: { code: 'unauthorized', message: 'Sign in' } }, { status: 401 })

function fillForm(password: string, confirmation: string) {
  fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'ada' } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
  fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: confirmation } })
  fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
}

describe('RegisterPage', () => {
  it('creates the account and returns to the next page', async () => {
    let sent: unknown = null
    mockApi({
      '/api/v1/auth/me': anonymous,
      '/api/v1/auth/register': (_url, init) => {
        sent = JSON.parse(init?.body as string)
        return Response.json(ADA, { status: 201 })
      },
    })

    const router = renderRoute('/register?next=/agents')
    fillForm('a-long-password', 'a-long-password')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/agents')
    })
    expect(sent).toEqual({ username: 'ada', password: 'a-long-password' })
  })

  it('checks that both passwords match before sending', async () => {
    const requested = mockApi({ '/api/v1/auth/me': anonymous })

    renderRoute('/register')
    await screen.findByLabelText('Confirm password')
    fillForm('a-long-password', 'another-password')

    expect(await screen.findByRole('alert')).toHaveTextContent('The passwords do not match.')
    expect(requested.some((url) => url.pathname === '/api/v1/auth/register')).toBe(false)
  })

  it('explains a taken username', async () => {
    mockApi({
      '/api/v1/auth/me': anonymous,
      '/api/v1/auth/register': () =>
        Response.json({ error: { code: 'username_taken', message: 'taken' } }, { status: 409 }),
    })

    renderRoute('/register')
    fillForm('a-long-password', 'a-long-password')

    expect(await screen.findByRole('alert')).toHaveTextContent('This username is already taken.')
  })
})
