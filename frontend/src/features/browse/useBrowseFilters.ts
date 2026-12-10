import { useCallback, useEffect, useMemo, useRef } from 'react'
import { useSearchParams } from 'react-router'

import { type BrowseFilters, filtersToParams, parseFilters } from '../../lib/filters'

/** Search, filters and page of a browsing page, kept in the URL so they can be shared. */
export function useBrowseFilters() {
  const [params, setParams] = useSearchParams()
  const filters = useMemo(() => parseFilters(params), [params])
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
    [setParams],
  )

  /** Changes some filters and goes back to the first page. `replace` suits typing, so each
   * keystroke doesn't add a history entry. */
  const update = useCallback(
    (patch: Partial<BrowseFilters>, options: { replace?: boolean } = {}) => {
      navigate(filtersToParams({ ...parseFilters(latest.current), ...patch }), options)
    },
    [navigate],
  )

  const setPage = useCallback(
    (next: number) => {
      navigate(filtersToParams(parseFilters(latest.current), next))
    },
    [navigate],
  )

  const clearAll = useCallback(() => {
    navigate(new URLSearchParams())
  }, [navigate])

  return { filters, page, update, setPage, clearAll }
}
