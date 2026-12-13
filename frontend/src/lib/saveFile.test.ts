import { afterEach, describe, expect, it, vi } from 'vitest'

import { saveFile } from './saveFile'

// jsdom has no blob URLs; each test installs its own.
const blobUrlMethods = {
  createObjectURL: Object.getOwnPropertyDescriptor(URL, 'createObjectURL'),
  revokeObjectURL: Object.getOwnPropertyDescriptor(URL, 'revokeObjectURL'),
}

describe('saveFile', () => {
  afterEach(() => {
    for (const [name, descriptor] of Object.entries(blobUrlMethods)) {
      if (descriptor) Object.defineProperty(URL, name, descriptor)
      else Reflect.deleteProperty(URL, name)
    }
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('clicks a temporary download link, then frees the blob URL', () => {
    vi.useFakeTimers()
    const create = vi.fn(() => 'blob:skill')
    const revoke = vi.fn()
    URL.createObjectURL = create
    URL.revokeObjectURL = revoke
    const clicked: { href: string; download: string; rel: string; attached: boolean }[] = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked.push({
        href: this.href,
        download: this.download,
        rel: this.rel,
        attached: document.body.contains(this),
      })
    })

    const blob = new Blob(['zip'])
    saveFile(blob, 'pdf.zip')

    expect(create).toHaveBeenCalledWith(blob)
    expect(clicked).toEqual([
      { href: 'blob:skill', download: 'pdf.zip', rel: 'noopener', attached: true },
    ])
    expect(document.body.querySelector('a')).toBeNull()
    expect(revoke).not.toHaveBeenCalled()

    vi.runAllTimers()
    expect(revoke).toHaveBeenCalledWith('blob:skill')
  })
})
