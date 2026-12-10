import type { ReactNode } from 'react'

import type { ThemePreference } from '../lib/theme'
import { useTheme } from '../lib/useTheme'

const ICON_PROPS = {
  viewBox: '0 0 16 16',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.5,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true,
} as const

const OPTIONS: { value: ThemePreference; label: string; icon: ReactNode }[] = [
  {
    value: 'system',
    label: 'Use system theme',
    icon: (
      <svg {...ICON_PROPS}>
        <rect x="1.75" y="2.75" width="12.5" height="8.5" rx="1.5" />
        <path d="M5.5 13.75h5M8 11.25v2.5" />
      </svg>
    ),
  },
  {
    value: 'light',
    label: 'Use light theme',
    icon: (
      <svg {...ICON_PROPS}>
        <circle cx="8" cy="8" r="3" />
        <path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3.05 3.05l1.06 1.06M11.89 11.89l1.06 1.06M3.05 12.95l1.06-1.06M11.89 4.11l1.06-1.06" />
      </svg>
    ),
  },
  {
    value: 'dark',
    label: 'Use dark theme',
    icon: (
      <svg {...ICON_PROPS}>
        <path d="M13.5 9.5A5.75 5.75 0 0 1 6.5 2.5a5.75 5.75 0 1 0 7 7Z" />
      </svg>
    ),
  },
]

/** Switches between the system, light and dark themes. */
export function ThemeToggle() {
  const { preference, setPreference } = useTheme()

  return (
    <div className="segmented" role="group" aria-label="Theme">
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          className="segmented__option"
          aria-label={option.label}
          aria-pressed={preference === option.value}
          title={option.label}
          onClick={() => {
            setPreference(option.value)
          }}
        >
          {option.icon}
        </button>
      ))}
    </div>
  )
}
