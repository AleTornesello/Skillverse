import { useCallback, useEffect, useMemo, useRef } from 'react'
import { useSearchParams } from 'react-router'

import { useCurrentUser } from '../../api/auth'
import { type BrowseFilters, filtersToParams, parseFilters } from '../../lib/filters'

/**
 * Search, filters and page of a browsing page, kept in the URL so they can be shared.
 *
 * The favorites filter only applies to signed-in users: a shared link that has it shows
 * anonymous visitors every item instead of an error.
 */
export function useBrowseFilters() {
  const [params, setParams] = useSearchParams()
  const { data: user } = useCurrentUser()
  const anonymous = user === null
  const filters = useMemo(() => {
    const parsed = parseFilters(params)
    return anonymous ? { ...parsed, favorites: undefined } : parsed
  }, [params, anonymous])
  const page = Math.max(1, Number(params.get('page')) || 1)

  // The router's functional update reads the params of the last render, so two updates in a row
  // (e.g. two inputs that finish their typing delay together) would drop the first one. Each
  // update builds on the newest params instead.
  const latest = useRef(params)
  useEffect(() => {
    latest.current = params
  }, [params])

  const navigate = useCallback(
    (next: URLSearchParams, options: { replace?: boolean } = {}) => {
      latest.current = next
      setParams(next, options)
    },
    // Stryker disable next-line ArrayDeclaration: an older `setParams` sets the same URL, as it is only given whole params
    [setParams],
  )

  /** Changes some filters and goes back to the first page. `replace` suits typing, so each
   * keystroke doesn't add a history entry. */
  const update = useCallback(
    (patch: Partial<BrowseFilters>, options: { replace?: boolean } = {}) => {
      navigate(filtersToParams({ ...parseFilters(latest.current), ...patch }), options)
    },
    // Stryker disable next-line ArrayDeclaration: an older `navigate` behaves the same (see above)
    [navigate],
  )

  const setPage = useCallback(
    (next: number) => {
      navigate(filtersToParams(parseFilters(latest.current), next))
    },
    // Stryker disable next-line ArrayDeclaration: an older `navigate` behaves the same (see above)
    [navigate],
  )

  const clearAll = useCallback(
    () => {
      navigate(new URLSearchParams())
    },
    // Stryker disable next-line ArrayDeclaration: an older `navigate` behaves the same (see above)
    [navigate],
  )

  return { filters, page, update, setPage, clearAll }
}
