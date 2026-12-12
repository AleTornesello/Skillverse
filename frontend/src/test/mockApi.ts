import { vi } from 'vitest'

function requestUrl(input: RequestInfo | URL): string {
  if (input instanceof Request) return input.url
  if (input instanceof URL) return input.href
  return input
}

type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response>

/**
 * Stubs `fetch`, routing each API call by path to a handler. Unknown paths return 404.
 * Returns the list of requested URLs, in call order.
 */
export function mockApi(handlers: Record<string, Handler>): URL[] {
  const requested: URL[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(requestUrl(input), 'https://test')
      requested.push(url)
      const handler = handlers[url.pathname]
      if (handler) return Promise.resolve(handler(url, init))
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
