import { useEffect, useState } from 'react'

/** Copies `text` to the clipboard and confirms it for a moment. `label` names what is copied
 * for screen readers, e.g. "the Claude Code command". */
export function CopyButton({ text, label }: Readonly<{ text: string; label: string }>) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')

  useEffect(() => {
    if (state === 'idle') return
    const timer = setTimeout(() => {
      setState('idle')
    }, 2000)
    return () => {
      clearTimeout(timer)
    }
  }, [state])

  const copy = () => {
    navigator.clipboard.writeText(text).then(
      () => {
        setState('copied')
      },
      () => {
        setState('failed')
      },
    )
  }

  const status = { idle: '', copied: 'Copied', failed: 'Copy failed' }[state]
  return (
    <>
      <button type="button" className="btn copy-button" onClick={copy}>
        {status || 'Copy'}
        <span className="visually-hidden"> {label}</span>
      </button>
      <span role="status" className="visually-hidden">
        {status}
      </span>
    </>
  )
}
