import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiDelete, apiGet, apiPost, apiPut } from './client'
import type { components } from './schema'

export type ReportCreate = components['schemas']['ReportCreate']
export type ReportRead = components['schemas']['ReportRead']
export type ReportReason = components['schemas']['ReportReason']
type ReportPage = components['schemas']['Page_ReportRead_']

/** Reports a problem with an item. Needs no account. */
export function useCreateReport() {
  return useMutation({
    mutationFn: (report: ReportCreate) => apiPost<ReportRead>('/api/v1/reports', report),
  })
}

/** Every report, last sent first. Needs the `reports:manage` permission. */
export function useReports({ page, pageSize }: { page: number; pageSize: number }) {
  return useQuery({
    queryKey: ['reports', { page, pageSize }],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
      return apiGet<ReportPage>(`/api/v1/reports?${params.toString()}`, signal)
    },
    placeholderData: keepPreviousData,
  })
}

/** Marks a report as read, or as unread. Needs the `reports:manage` permission. */
export function useMarkReport() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, read }: { id: string; read: boolean }) => {
      const path = `/api/v1/reports/${encodeURIComponent(id)}/read`
      return read ? apiPut(path) : apiDelete(path)
    },
    // Awaited, so the button stays disabled until the list shows the change.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['reports'] }),
  })
}
