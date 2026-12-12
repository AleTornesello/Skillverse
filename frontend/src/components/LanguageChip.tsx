import type { CSSProperties } from 'react'

import { LANGUAGE_LOGOS } from '../lib/languageLogos'

/**
 * A badge with a repository's main programming language. Known languages get their logo on the
 * left and a tint of the logo's color; any other language is a plain grey chip with the name alone.
 */
export function LanguageChip({ language }: Readonly<{ language: string }>) {
  const logo = LANGUAGE_LOGOS[language.toLowerCase()]
  const className = logo?.color
    ? 'badge language-chip language-chip--tinted'
    : 'badge language-chip'
  const style = logo?.color ? ({ '--chip-color': logo.color } as CSSProperties) : undefined
  return (
    <span className={className} style={style} data-language={language}>
      {logo && (
        <svg
          className="language-chip__logo"
          viewBox="0 0 24 24"
          aria-hidden="true"
          focusable="false"
        >
          <path d={logo.path} fill="currentColor" />
        </svg>
      )}
      {language}
    </span>
  )
}
