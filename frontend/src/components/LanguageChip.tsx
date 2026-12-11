import { LANGUAGE_LOGO_PATHS } from '../lib/languageLogos'

/**
 * A badge with a repository's main programming language. Known languages get their logo on the
 * left; any other language is a plain grey chip with the name alone.
 */
export function LanguageChip({ language }: Readonly<{ language: string }>) {
  const path = LANGUAGE_LOGO_PATHS[language.toLowerCase()]
  return (
    <span className="badge language-chip" data-language={language}>
      {path && (
        <svg
          className="language-chip__logo"
          viewBox="0 0 24 24"
          aria-hidden="true"
          focusable="false"
        >
          <path d={path} fill="currentColor" />
        </svg>
      )}
      {language}
    </span>
  )
}
