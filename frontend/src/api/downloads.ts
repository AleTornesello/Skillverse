import { useMutation } from '@tanstack/react-query'

import { saveFile } from '../lib/saveFile'
import type { ItemKind } from './catalog'
import { apiGetFile } from './client'

const PLURAL: Record<ItemKind, 'skills' | 'agents' | 'workflows'> = {
  skill: 'skills',
  agent: 'agents',
  workflow: 'workflows',
}

export interface DownloadTarget {
  kind: ItemKind
  id: string
  name: string
}

/** The API path that serves an item's file: a zip of a skill's folder, or an agent's or
 * workflow's file. */
export function downloadPath({ kind, id }: Pick<DownloadTarget, 'kind' | 'id'>): string {
  return `/api/v1/${PLURAL[kind]}/${encodeURIComponent(id)}/download`
}

/** Downloads an item's file from the API and hands it to the browser to save. */
export function useDownloadItem() {
  return useMutation({
    mutationFn: async (target: DownloadTarget) => {
      const fallback = target.kind === 'skill' ? `${target.name}.zip` : `${target.name}.md`
      const file = await apiGetFile(downloadPath(target), fallback)
      saveFile(file.blob, file.filename)
      return file.filename
    },
  })
}
