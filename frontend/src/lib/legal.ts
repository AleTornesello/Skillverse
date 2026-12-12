// Who runs the site, for the privacy policy and terms pages. Set at build time (see .env.example).

export const LEGAL_CONTROLLER_NAME =
  import.meta.env.VITE_LEGAL_CONTROLLER_NAME?.trim() || 'Alessandro Tornesello'

/** Email for privacy requests, or null when not configured (the pages then point to GitHub). */
export const LEGAL_CONTACT_EMAIL = import.meta.env.VITE_LEGAL_CONTACT_EMAIL?.trim() || null

export const LEGAL_CONTACT_FALLBACK_URL = 'https://github.com/AleTornesello'

/** Date shown as "Last updated" on both pages. Change it whenever their content changes. */
export const LEGAL_LAST_UPDATED = '12 December 2026'
