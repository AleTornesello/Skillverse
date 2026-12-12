/**
 * A same-site path to return to after signing in, from the `next` query parameter. Anything else
 * (absolute or protocol-relative URLs, the sign-in pages themselves) becomes `/`.
 */
export function safeNextPath(value: string | null | undefined): string {
  if (!value?.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) return '/'
  if (/^\/(login|register)(\/|\?|$)/.test(value)) return '/'
  return value
}

/** The sign-in page URL that comes back to `path` afterwards. */
export function loginPath(path: string): string {
  const next = safeNextPath(path)
  return next === '/' ? '/login' : `/login?${new URLSearchParams({ next }).toString()}`
}

// Errors the API sends back to the sign-in page (`/login?error=...`) after a social sign-in.
const OAUTH_FAILED = 'Sign-in with that provider failed. Please try again.'
const SIGN_IN_ERRORS: Partial<Record<string, string>> = {
  oauth_cancelled: 'Sign-in was cancelled.',
  oauth_failed: OAUTH_FAILED,
}

export function signInErrorMessage(code: string | null): string | null {
  if (!code) return null
  return SIGN_IN_ERRORS[code] ?? OAUTH_FAILED
}

export const USERNAME_PATTERN = '[A-Za-z0-9_\\-]{3,32}'
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 128
