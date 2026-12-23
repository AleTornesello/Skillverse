import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiGet, apiPost } from './client'
import type { components } from './schema'

export type IndexJobRead = components['schemas']['IndexJobRead']
export type IndexJobDetailRead = components['schemas']['IndexJobDetailRead']
export type SearchParams = components['schemas']['SearchParams']
export type QueryTrace = components['schemas']['QueryTrace']
export type QueryTraceStatus = components['schemas']['QueryTraceStatus']
export type IndexJobStatus = components['schemas']['IndexJobStatus']
export type ScanOptions = components['schemas']['ScanOptionsRead']
type IndexJobRun = components['schemas']['IndexJobRunRead']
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

const POLL_INTERVAL_MS = 4_000
// A scan the host killed says "running" for good: stop following it.
const MAX_SCAN_MS = 10 * 60_000
// A scan just started takes a moment to show up in the list.
const START_DELAY_MS = 20_000

function isRunning(job: IndexJobDetailRead): boolean {
  return job.status === 'running' && Date.now() - Date.parse(job.started_at) < MAX_SCAN_MS
}

/** Which search results a scan reads. What is left out keeps the API's default. */
export interface ScanRequest {
  /** Indexes in `ScanOptions.queries`. */
  queries?: number[]
  startPage?: number
  pages?: number
  pageSize?: number
}

/** What can be chosen when starting a scan. Needs the `index-jobs:run` permission. */
export function useScanOptions() {
  return useQuery({
    queryKey: ['index-jobs', 'options'],
    queryFn: ({ signal }) => apiGet<ScanOptions>('/api/v1/index-jobs/options', signal),
    staleTime: Infinity,
  })
}

/** Starts a scan, which goes on in the background. Needs the `index-jobs:run` permission. */
export function useStartScan() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ queries = [], startPage, pages, pageSize }: ScanRequest) => {
      const params = new URLSearchParams(queries.map((index) => ['queries', String(index)]))
      if (startPage) params.set('start_page', String(startPage))
      if (pages) params.set('pages', String(pages))
      if (pageSize) params.set('page_size', String(pageSize))
      const query = params.size > 0 ? `?${params.toString()}` : ''
      return apiPost<IndexJobRun>(`/api/v1/index-jobs/manual${query}`)
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['index-jobs', 'list'] }),
  })
}

interface IndexJobsQuery {
  page: number
  pageSize: number
  /** When a scan was last started from this page (epoch ms). */
  startedAt?: number
}

/**
 * Every scan, last started first, refreshed while one runs. Needs the `index-jobs:read`
 * permission.
 */
export function useIndexJobs({ page, pageSize, startedAt = 0 }: IndexJobsQuery) {
  return useQuery({
    queryKey: ['index-jobs', 'list', { page, pageSize }],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
      return apiGet<IndexJobPage>(`/api/v1/index-jobs?${params.toString()}`, signal)
    },
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) =>
      Date.now() - startedAt < START_DELAY_MS || state.data?.items.some(isRunning)
        ? POLL_INTERVAL_MS
        : false,
  })
}
