import type { ReactNode } from 'react'

import { ApiError } from '../api/client'

interface QueryStateProps {
  isPending: boolean
  error: Error | null
  isEmpty?: boolean
  loadingLabel?: string
  emptyLabel?: ReactNode
  children: ReactNode
}

/** Renders the loading, error or empty state of a query, or its content. */
export function QueryState({
  isPending,
  error,
  isEmpty = false,
  loadingLabel = 'Loading…',
  emptyLabel = 'Nothing here yet.',
  children,
}: QueryStateProps) {
  if (isPending) {
    return (
      <p className="state" role="status">
        {loadingLabel}
      </p>
    )
  }
  if (error) {
    const message =
      error instanceof ApiError && error.status === 404
        ? 'Not found.'
        : 'Something went wrong while loading. Please try again.'
    return (
      <p className="state state--error" role="alert">
        {message}
      </p>
    )
  }
  if (isEmpty) return <p className="state">{emptyLabel}</p>
  return <>{children}</>
}
