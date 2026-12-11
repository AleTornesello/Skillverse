import { useLayoutEffect } from 'react'
import { NavigationType, useLocation, useNavigationType } from 'react-router'

/** Starts each newly opened page at the top. Only the path counts, so changing a filter or the
 * selected item (query string) keeps the scroll position, and back/forward (`POP`) is left to the
 * browser so the previous page comes back where it was. */
export function ScrollToTop() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()

  useLayoutEffect(() => {
    if (navigationType !== NavigationType.Pop) window.scrollTo(0, 0)
    // Runs on path changes only: a query-only navigation must not move the page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname])

  return null
}
