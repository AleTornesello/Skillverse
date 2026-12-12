import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { configDefaults, defineConfig } from 'vitest/config'

// In development the Vite server proxies API calls to the backend, so the web app can use
// same-origin URLs. Override the target with API_PROXY_TARGET (e.g. inside docker compose).
const apiProxyTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

// Public address of the site, for the absolute URLs that link previews need (og:image, og:url).
// On Vercel it defaults to the production domain; elsewhere set VITE_SITE_URL at build time.
const vercelHost = process.env.VERCEL_PROJECT_PRODUCTION_URL
const siteUrl = (process.env.VITE_SITE_URL || (vercelHost ? `https://${vercelHost}` : '')).replace(
  /\/+$/,
  '',
)

/** Fills `%SITE_URL%` in index.html (left relative when no site URL is known, e.g. in dev). */
function siteUrlPlugin(): Plugin {
  return {
    name: 'skillverse-site-url',
    transformIndexHtml: (html) => html.replaceAll('%SITE_URL%', siteUrl),
  }
}

export default defineConfig({
  plugins: [react(), siteUrlPlugin()],
  server: {
    proxy: {
      '/api': apiProxyTarget,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Stryker's sandboxes hold a copy of the tests; an interrupted run can leave one behind.
    exclude: [...configDefaults.exclude, '.stryker-tmp/**'],
  },
})
