import type { ReactNode } from 'react'

import { LEGAL_LAST_UPDATED } from '../../lib/legal'

/** Layout of the privacy policy and terms pages. */
export function LegalDocument({
  title,
  children,
}: Readonly<{ title: string; children: ReactNode }>) {
  return (
    <main className="page legal-page">
      <article className="legal">
        <h1>{title}</h1>
        <p className="legal__updated">Last updated: {LEGAL_LAST_UPDATED}</p>
        {children}
      </article>
    </main>
  )
}
