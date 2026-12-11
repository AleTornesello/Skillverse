/** Offers `blob` to the user as a download named `filename`. */
export function saveFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.rel = 'noopener'
  document.body.append(link)
  link.click()
  link.remove()
  // Revoked on the next tick: some browsers start reading the URL only after `click()` returns.
  setTimeout(() => {
    URL.revokeObjectURL(url)
  }, 0)
}
