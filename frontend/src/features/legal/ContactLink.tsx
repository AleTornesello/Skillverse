import { LEGAL_CONTACT_EMAIL, LEGAL_CONTACT_FALLBACK_URL } from '../../lib/legal'

/** How to reach the site's operator: the configured email, else their GitHub profile. */
export function ContactLink() {
  if (LEGAL_CONTACT_EMAIL) {
    return <a href={`mailto:${LEGAL_CONTACT_EMAIL}`}>{LEGAL_CONTACT_EMAIL}</a>
  }
  return (
    <a href={LEGAL_CONTACT_FALLBACK_URL} target="_blank" rel="noreferrer noopener">
      the operator&apos;s GitHub profile
    </a>
  )
}
