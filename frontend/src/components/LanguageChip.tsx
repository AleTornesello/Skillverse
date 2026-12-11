import { LANGUAGE_LOGO_PATHS } from '../lib/languageLogos'

/** Generic "</>" mark for languages without a logo of their own. */
function CodeIcon() {
  return (
    <svg
      className="language-chip__logo"
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="m8 6-6 6 6 6" />
      <path d="m16 6 6 6-6 6" />
    </svg>
  )
}

/** A badge with a repository's main programming language and its logo. */
export function LanguageChip({ language }: Readonly<{ language: string }>) {
  const path = LANGUAGE_LOGO_PATHS[language.toLowerCase()]
  return (
    <span className="badge language-chip" data-language={language}>
      {path ? (
        <svg
          className="language-chip__logo"
          viewBox="0 0 24 24"
          aria-hidden="true"
          focusable="false"
        >
          <path d={path} fill="currentColor" />
        </svg>
      ) : (
        <CodeIcon />
      )}
      {language}
    </span>
  )
}
