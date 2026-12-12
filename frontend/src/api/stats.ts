import { useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

export type PlatformStatsRead = components['schemas']['PlatformStatsRead']
export type RepositoryStats = components['schemas']['RepositoryStats']
export type GrowthPoint = components['schemas']['GrowthPoint']

/** Totals over the whole catalog, for the stats page. */
export function usePlatformStats() {
  return useQuery({
    queryKey: ['stats'],
    queryFn: ({ signal }) => apiGet<PlatformStatsRead>('/api/v1/stats', signal),
    // The API caches the totals for a few minutes; scans only run a few times a day.
    staleTime: 5 * 60_000,
  })
}
