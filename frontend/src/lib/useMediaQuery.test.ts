import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useMediaQuery } from './useMediaQuery'

function stubMatchMedia(matching: string) {
  const listeners = new Set<() => void>()
  const state = { matching }
  vi.stubGlobal('matchMedia', (query: string) => ({
    get matches() {
      return query === state.matching
    },
    addEventListener: (type: string, listener: () => void) => {
      if (type === 'change') listeners.add(listener)
    },
    removeEventListener: (type: string, listener: () => void) => {
      if (type === 'change') listeners.delete(listener)
    },
  }))
  return {
    listeners,
    match(query: string) {
      state.matching = query
      for (const listener of listeners) listener()
    },
  }
}

describe('useMediaQuery', () => {
  it('follows the media query and stops listening when unmounted', () => {
    const media = stubMatchMedia('(max-width: 10rem)')
    const { result, unmount } = renderHook(() => useMediaQuery('(max-width: 10rem)'))
    expect(result.current).toBe(true)

    act(() => {
      media.match('none')
    })
    expect(result.current).toBe(false)

    unmount()
    expect(media.listeners.size).toBe(0)
  })

  it('listens to the new query when it changes', () => {
    stubMatchMedia('b')
    const { result, rerender } = renderHook(({ query }) => useMediaQuery(query), {
      initialProps: { query: 'a' },
    })
    expect(result.current).toBe(false)

    rerender({ query: 'b' })

    expect(result.current).toBe(true)
  })

  it('stops listening to the old query when it changes', () => {
    const subscribed = new Set<string>()
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      addEventListener: () => subscribed.add(query),
      removeEventListener: () => subscribed.delete(query),
    }))
    const { rerender } = renderHook(({ query }) => useMediaQuery(query), {
      initialProps: { query: 'a' },
    })

    rerender({ query: 'b' })

    expect([...subscribed]).toEqual(['b'])
  })

  it('does not match where media queries are not supported', () => {
    vi.stubGlobal('matchMedia', undefined)

    expect(renderHook(() => useMediaQuery('a')).result.current).toBe(false)
  })
})
