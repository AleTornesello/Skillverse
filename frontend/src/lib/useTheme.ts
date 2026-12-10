import { useEffect, useState } from 'react'

import {
  applyTheme,
  onSystemThemeChange,
  readThemePreference,
  resolveTheme,
  storeThemePreference,
  type ThemePreference,
} from './theme'

/** The user's theme preference, applied to the document and kept in localStorage. */
export function useTheme() {
  const [preference, setPreference] = useState<ThemePreference>(readThemePreference)

  useEffect(() => {
    applyTheme(resolveTheme(preference))
    if (preference !== 'system') return undefined
    return onSystemThemeChange(() => {
      applyTheme(resolveTheme('system'))
    })
  }, [preference])

  const changePreference = (next: ThemePreference) => {
    storeThemePreference(next)
    setPreference(next)
  }

  return { preference, setPreference: changePreference }
}
