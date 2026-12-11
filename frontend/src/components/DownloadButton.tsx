import type { ItemKind } from '../api/catalog'
import { useDownloadItem } from '../api/downloads'
import { DownloadIcon } from './DownloadIcon'

interface DownloadButtonProps {
  kind: ItemKind
  id: string
  name: string
}

const LABELS: Record<ItemKind, string> = {
  skill: 'Download .zip',
  agent: 'Download file',
  workflow: 'Download .md',
}

/** Downloads a skill (as a zip of its folder), an agent or a workflow (its file), with errors
 * shown inline. */
export function DownloadButton({ kind, id, name }: Readonly<DownloadButtonProps>) {
  const download = useDownloadItem()

  return (
    <span className="download">
      <button
        type="button"
        className="btn btn--primary"
        onClick={() => {
          download.mutate({ kind, id, name })
        }}
        disabled={download.isPending}
      >
        <DownloadIcon />
        {download.isPending ? 'Preparing…' : LABELS[kind]}
      </button>
      {download.error && (
        <span className="download__error" role="alert">
          {download.error.message}
        </span>
      )}
    </span>
  )
}
