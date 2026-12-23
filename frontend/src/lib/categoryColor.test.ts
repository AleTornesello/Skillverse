import { describe, expect, it } from 'vitest'

import { categoryColorProps } from './categoryColor'

describe('categoryColorProps', () => {
  it('sets the hue of a known category', () => {
    expect(categoryColorProps('testing')).toEqual({ style: { '--category-hue': 143 } })
    expect(categoryColorProps('media')).toEqual({ style: { '--category-hue': 0 } })
  })

  it.each(['uncategorized', 'something-new', 'constructor'])('keeps %s neutral', (slug) => {
    expect(categoryColorProps(slug)).toEqual({ 'data-neutral': '' })
  })
})
