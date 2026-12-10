import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// In development the Vite server proxies API calls to the backend, so the web app can use
// same-origin URLs. Override the target with API_PROXY_TARGET (e.g. inside docker compose).
const apiProxyTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': apiProxyTarget,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
