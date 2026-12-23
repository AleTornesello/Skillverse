import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

export type IndexJobRead = components['schemas']['IndexJobRead']
export type IndexJobDetailRead = components['schemas']['IndexJobDetailRead']
export type SearchParams = components['schemas']['SearchParams']
export type QueryTrace = components['schemas']['QueryTrace']
export type QueryTraceStatus = components['schemas']['QueryTraceStatus']
export type IndexJobStatus = components['schemas']['IndexJobStatus']
type IndexJobPage = components['schemas']['Page_IndexJobDetailRead_']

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

/** Every scan, last started first. Needs the `index-jobs:read` permission. */
export function useIndexJobs({ page, pageSize }: { page: number; pageSize: number }) {
  return useQuery({
    queryKey: ['index-jobs', 'list', { page, pageSize }],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
      return apiGet<IndexJobPage>(`/api/v1/index-jobs?${params.toString()}`, signal)
    },
    placeholderData: keepPreviousData,
  })
}
