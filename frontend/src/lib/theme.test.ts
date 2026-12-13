import { renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { onSystemThemeChange, readThemePreference, THEME_STORAGE_KEY } from './theme'
import { useTheme } from './useTheme'

/** A `matchMedia` stub whose colour scheme can be switched, firing its `change` listeners. */
function stubSystemTheme(initial: 'light' | 'dark') {
  let theme = initial
  const listeners = new Map<string, Set<() => void>>()
  const query = {
    get matches() {
      return theme === 'light'
    },
    addEventListener: vi.fn((type: string, listener: () => void) => {
      if (!listeners.has(type)) listeners.set(type, new Set())
      listeners.get(type)?.add(listener)
    }),
    removeEventListener: vi.fn((type: string, listener: () => void) => {
      listeners.get(type)?.delete(listener)
    }),
  }
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => query),
  )
  return {
    query,
    switchTo(next: 'light' | 'dark') {
      theme = next
      for (const listener of listeners.get('change') ?? []) listener()
    },
  }
}

describe('theme', () => {
  afterEach(() => {
    window.localStorage.clear()
    vi.restoreAllMocks()
  })

  it('falls back to the system theme when storage cannot be read', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(readThemePreference()).toBe('system')
  })

  it('listens to system theme changes until unsubscribed', () => {
    const system = stubSystemTheme('dark')
    const listener = vi.fn()

    const unsubscribe = onSystemThemeChange(listener)
    system.switchTo('light')
    expect(listener).toHaveBeenCalledTimes(1)

    unsubscribe()
    system.switchTo('dark')
    expect(listener).toHaveBeenCalledTimes(1)
    expect(system.query.removeEventListener).toHaveBeenCalledWith('change', listener)
  })

  it('follows the system theme while the preference is "system"', () => {
    const system = stubSystemTheme('dark')
    renderHook(() => useTheme())
    expect(document.documentElement.dataset.theme).toBe('dark')

    system.switchTo('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('ignores system changes once a theme is chosen', () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, 'dark')
    const system = stubSystemTheme('dark')
    renderHook(() => useTheme())

    system.switchTo('light')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })
})
