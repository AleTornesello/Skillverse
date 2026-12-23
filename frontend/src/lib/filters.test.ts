import { describe, expect, it } from 'vitest'

import {
  activeFilterCount,
  effectiveSort,
  filtersQuery,
  filtersToParams,
  hasCriteria,
  parseFilters,
  toQueryFilters,
  updatedRange,
} from './filters'

const NOW = new Date('2026-12-10T22:30:00Z')

describe('filters', () => {
  it('reads known values from the URL and drops the rest', () => {
    const filters = parseFilters(
      new URLSearchParams('q=+react+&model=claude&repo=acme/tools&updated=year&sort=updated'),
    )
    expect(filters).toEqual({
      q: 'react',
      model: 'claude',
      repo: 'acme/tools',
      updated: 'year',
      sort: 'updated',
    })

    const junk = parseFilters(new URLSearchParams('model=nope&repo=a b&updated=soon&sort=x&q='))
    expect(junk).toEqual({
      q: undefined,
      model: undefined,
      repo: undefined,
      updated: undefined,
      sort: undefined,
    })
  })

  it('writes filters back without empty values, resetting to the first page', () => {
    expect(filtersToParams({ q: 'lint', model: 'gpt' }).toString()).toBe('q=lint&model=gpt')
    expect(filtersToParams({ repo: 'acme' }, 3).toString()).toBe('repo=acme&page=3')
    expect(filtersQuery({})).toBe('')
    expect(filtersQuery({ updated: 'month' })).toBe('?updated=month')
  })

  it('reads and writes the sub-category without counting it as a filter', () => {
    expect(parseFilters(new URLSearchParams('sub=unit-tests-tdd')).sub).toBe('unit-tests-tdd')
    expect(parseFilters(new URLSearchParams('sub=')).sub).toBeUndefined()
    expect(parseFilters(new URLSearchParams('sub=a%20b')).sub).toBeUndefined()
    expect(parseFilters(new URLSearchParams('sub=!qa')).sub).toBeUndefined()
    expect(parseFilters(new URLSearchParams(`sub=${'x'.repeat(101)}`)).sub).toBeUndefined()
    expect(filtersToParams({ q: 'lint', sub: 'qa' }).toString()).toBe('q=lint&sub=qa')
    expect(hasCriteria({ sub: 'qa' })).toBe(false)
  })

  it('reads stars and the per-project limit as positive whole numbers', () => {
    expect(parseFilters(new URLSearchParams('stars=100&per_repo=3'))).toMatchObject({
      stars: 100,
      perRepo: 3,
    })
    expect(parseFilters(new URLSearchParams('stars=0&per_repo=101'))).toMatchObject({
      stars: undefined,
      perRepo: undefined,
    })
    expect(parseFilters(new URLSearchParams('stars=1e3&per_repo=-2'))).toMatchObject({
      stars: undefined,
      perRepo: undefined,
    })
    expect(filtersToParams({ stars: 500, perRepo: 4 }).toString()).toBe('stars=500&per_repo=4')
  })

  it('accepts the smallest and largest counts', () => {
    expect(parseFilters(new URLSearchParams('stars=1&per_repo=100'))).toMatchObject({
      stars: 1,
      perRepo: 100,
    })
  })

  it('trims the repository filter before checking it', () => {
    expect(parseFilters(new URLSearchParams('repo=+acme/tools+')).repo).toBe('acme/tools')
  })

  it('has criteria when searching or when any advanced filter is set', () => {
    expect(hasCriteria({})).toBe(false)
    expect(hasCriteria({ sort: 'name' })).toBe(false)
    expect(hasCriteria({ q: 'x' })).toBe(true)
    expect(hasCriteria({ model: 'claude' })).toBe(true)
  })

  it('keeps the favorites filter in the URL as favorites=1', () => {
    expect(parseFilters(new URLSearchParams('favorites=1')).favorites).toBe(true)
    expect(parseFilters(new URLSearchParams('favorites=yes')).favorites).toBeUndefined()
    expect(filtersQuery({ favorites: true })).toBe('?favorites=1')
    expect(filtersQuery({ favorites: false })).toBe('')
    expect(activeFilterCount({ favorites: true })).toBe(1)
    expect(hasCriteria({ favorites: true })).toBe(true)
    expect(toQueryFilters({ favorites: true }, NOW)).toEqual({ favorites: true })
  })

  it('counts advanced filters but not the search text or the sort', () => {
    expect(activeFilterCount({ q: 'x', sort: 'name' })).toBe(0)
    expect(activeFilterCount({ model: 'claude', repo: 'acme', updated: 'outdated' })).toBe(3)
    expect(activeFilterCount({ stars: 100, perRepo: 3 })).toBe(2)
  })

  it('sorts by best match only while searching', () => {
    expect(effectiveSort({})).toBe('stars_desc')
    expect(effectiveSort({ q: 'x' })).toBe('relevance')
    expect(effectiveSort({ sort: 'relevance' })).toBe('stars_desc')
    expect(effectiveSort({ sort: 'name' })).toBe('name')
    expect(effectiveSort({ q: 'x', sort: 'updated' })).toBe('updated')
  })

  it('turns "last updated" choices into date bounds from the start of the day', () => {
    expect(updatedRange(undefined, NOW)).toEqual({})
    expect(updatedRange('month', NOW)).toEqual({ updatedAfter: '2026-11-10T00:00:00.000Z' })
    expect(updatedRange('quarter', NOW)).toEqual({ updatedAfter: '2026-09-10T00:00:00.000Z' })
    expect(updatedRange('current', NOW)).toEqual({ updatedAfter: '2026-07-10T00:00:00.000Z' })
    expect(updatedRange('outdated', NOW)).toEqual({ updatedBefore: '2026-07-10T00:00:00.000Z' })
  })

  it('maps URL filters to API filters', () => {
    expect(toQueryFilters({ q: 'x', model: 'claude', repo: 'acme', updated: 'year' }, NOW)).toEqual(
      {
        q: 'x',
        modelFamily: 'claude',
        repository: 'acme',
        updatedAfter: '2025-12-10T00:00:00.000Z',
      },
    )
  })
})
