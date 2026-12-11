import type { ItemKind } from '../api/catalog'
import { useDownloadItem } from '../api/downloads'
import { DownloadIcon } from './DownloadIcon'

interface DownloadButtonProps {
  kind: ItemKind
  id: string
  name: string
  /** `primary` on the detail page; `compact` on list cards. */
  variant?: 'primary' | 'compact'
}

/** Downloads a skill (as a zip of its folder) or an agent (its file), with errors shown inline. */
export function DownloadButton({
  kind,
  id,
  name,
  variant = 'primary',
}: Readonly<DownloadButtonProps>) {
  const download = useDownloadItem()
  const label = kind === 'skill' ? 'Download .zip' : 'Download file'
  const className =
    variant === 'primary'
      ? 'btn btn--primary download-button'
      : 'btn download-button download-button--compact'

  return (
    <span className="download">
      <button
        type="button"
        className={className}
        onClick={() => {
          download.mutate({ kind, id, name })
        }}
        disabled={download.isPending}
        aria-label={variant === 'compact' ? `${label}: ${name}` : undefined}
      >
        <DownloadIcon />
        {download.isPending ? 'Preparing…' : label}
      </button>
      {download.error && (
        <span className="download__error" role="alert">
          {download.error.message}
        </span>
      )}
    </span>
  )
}
