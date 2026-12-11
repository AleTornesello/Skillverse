import { useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

export type IndexJobRead = components['schemas']['IndexJobRead']

/** The last scan that finished (a partial one counts). Fails with a 404 before the first scan. */
export function useLatestIndexJob() {
  return useQuery({
    queryKey: ['index-jobs', 'latest'],
    queryFn: ({ signal }) => apiGet<IndexJobRead>('/api/v1/index-jobs/latest', signal),
    // Scans run a few times a day: no need to ask again on every page.
    staleTime: 5 * 60_000,
    retry: false,
  })
}
