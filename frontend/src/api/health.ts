import { useQuery } from '@tanstack/react-query'

import { apiGet } from './client'
import type { components } from './schema'

export type HealthRead = components['schemas']['HealthRead']

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => apiGet<HealthRead>('/api/v1/health', signal),
    retry: false,
  })
}
