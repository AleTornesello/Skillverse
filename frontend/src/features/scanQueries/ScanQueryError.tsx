import { ApiError } from '../../api/client'

/** Why a change to the queries failed; nothing without an error. */
export function ScanQueryError({ error }: Readonly<{ error: Error | null }>) {
  if (!error) return null
  return (
    <p className="state--inline state--error" role="alert">
      {error instanceof ApiError && error.code === 'scan_query_exists'
        ? 'This query is already in the list.'
        : 'Could not save the change. Please try again.'}
    </p>
  )
}
