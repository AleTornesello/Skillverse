import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiDelete, apiGet, apiPatch, apiPost } from './client'
import type { components } from './schema'

export type ScanQueryRead = components['schemas']['ScanQueryRead']
type ScanQueryUpdate = components['schemas']['ScanQueryUpdate']
type ScanQueryPage = components['schemas']['Page_ScanQueryRead_']

const PATH = '/api/v1/scan-queries'

/** The GitHub searches that scans run, oldest first. Needs the `scan-queries:manage` permission. */
export function useScanQueries({ page, pageSize }: { page: number; pageSize: number }) {
  return useQuery({
    queryKey: ['scan-queries', { page, pageSize }],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
      return apiGet<ScanQueryPage>(`${PATH}?${params.toString()}`, signal)
    },
    placeholderData: keepPreviousData,
  })
}

/** Reloads the queries, and the ones the form that starts a scan offers. */
function useReload() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ['scan-queries'] }),
      queryClient.invalidateQueries({ queryKey: ['index-jobs', 'options'] }),
    ])
}

export function useCreateScanQuery() {
  const onSuccess = useReload()
  return useMutation({
    mutationFn: (query: string) => apiPost<ScanQueryRead>(PATH, { query }),
    onSuccess,
  })
}

/** Edits, enables or disables a query. */
export function useUpdateScanQuery(id: string) {
  const onSuccess = useReload()
  return useMutation({
    mutationFn: (changes: ScanQueryUpdate) =>
      apiPatch<ScanQueryRead>(`${PATH}/${encodeURIComponent(id)}`, changes),
    onSuccess,
  })
}

export function useDeleteScanQuery(id: string) {
  const onSuccess = useReload()
  return useMutation({
    mutationFn: () => apiDelete(`${PATH}/${encodeURIComponent(id)}`),
    onSuccess,
  })
}
