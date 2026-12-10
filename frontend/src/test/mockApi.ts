import { vi } from 'vitest'

type Handler = (url: URL) => Response | Promise<Response>

/**
 * Stubs `fetch`, routing each API call by path to a handler. Unknown paths return 404.
 * Returns the list of requested URLs, in call order.
 */
export function mockApi(handlers: Record<string, Handler>): URL[] {
  const requested: URL[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const raw = input instanceof Request ? input.url : input instanceof URL ? input.href : input
      const url = new URL(raw, 'http://test')
      requested.push(url)
      const handler = handlers[url.pathname]
      if (handler) return Promise.resolve(handler(url))
      return Promise.resolve(
        Response.json({ error: { code: 'not_found', message: 'Not Found' } }, { status: 404 }),
      )
    }),
  )
  return requested
}

export function page(items: unknown[], extra: { total?: number } = {}) {
  return Response.json({ items, total: extra.total ?? items.length, page: 1, page_size: 20 })
}
