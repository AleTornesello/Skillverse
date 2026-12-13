import { describe, expect, it } from 'vitest'

import { loginPath, safeNextPath, signInErrorMessage } from './auth'

describe('safeNextPath', () => {
  it.each([
    [null, '/'],
    ['', '/'],
    ['/skills?q=x', '/skills?q=x'],
    ['https://evil.example', '/'],
    ['//evil.example', '/'],
    ['/\\evil.example', '/'],
    ['/login', '/'],
    ['/register?next=/x', '/'],
    ['/login-help', '/login-help'],
    ['/docs/login', '/docs/login'],
  ])('%s -> %s', (value, expected) => {
    expect(safeNextPath(value)).toBe(expected)
  })
})

describe('loginPath', () => {
  it('comes back to the current page', () => {
    expect(loginPath('/skills?q=a b')).toBe('/login?next=%2Fskills%3Fq%3Da+b')
    expect(loginPath('/')).toBe('/login')
  })
})

describe('signInErrorMessage', () => {
  it('explains known errors and falls back for unknown ones', () => {
    expect(signInErrorMessage(null)).toBeNull()
    expect(signInErrorMessage('oauth_cancelled')).toBe('Sign-in was cancelled.')
    expect(signInErrorMessage('weird')).toMatch(/failed/)
  })
})
