export type ThemePreference = 'system' | 'light' | 'dark'
export type Theme = 'light' | 'dark'

export const THEME_PREFERENCES: readonly ThemePreference[] = ['system', 'light', 'dark']

/** localStorage key; keep in sync with the inline script in index.html. */
export const THEME_STORAGE_KEY = 'skillverse-theme'

const LIGHT_QUERY = '(prefers-color-scheme: light)'

function isThemePreference(value: unknown): value is ThemePreference {
  return THEME_PREFERENCES.some((preference) => preference === value)
}

export function readThemePreference(): ThemePreference {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY)
    return isThemePreference(stored) ? stored : 'system'
  } catch {
    return 'system'
  }
}

export function storeThemePreference(preference: ThemePreference): void {
  try {
    if (preference === 'system') window.localStorage.removeItem(THEME_STORAGE_KEY)
    else window.localStorage.setItem(THEME_STORAGE_KEY, preference)
  } catch {
    // Storage can be unavailable (private mode, blocked cookies): the choice lasts this visit.
  }
}

function lightMediaQuery(): MediaQueryList | undefined {
  return typeof window.matchMedia === 'function' ? window.matchMedia(LIGHT_QUERY) : undefined
}

export function systemTheme(): Theme {
  return lightMediaQuery()?.matches ? 'light' : 'dark'
}

export function resolveTheme(preference: ThemePreference): Theme {
  return preference === 'system' ? systemTheme() : preference
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
}

/** Calls `listener` when the system colour scheme changes. Returns the unsubscribe function. */
export function onSystemThemeChange(listener: () => void): () => void {
  const query = lightMediaQuery()
  if (!query) return () => undefined
  query.addEventListener('change', listener)
  return () => {
    query.removeEventListener('change', listener)
  }
}
