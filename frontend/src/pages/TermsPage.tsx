import { Link } from 'react-router'

import { ContactLink } from '../features/legal/ContactLink'
import { LegalDocument } from '../features/legal/LegalDocument'
import { LEGAL_CONTROLLER_NAME } from '../lib/legal'
import { TERMS_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

export function TermsPage() {
  usePageMeta(TERMS_META)

  return (
    <LegalDocument title="Terms of use">
      <p>
        Skillverse is a free directory of AI agents, skills and agentic workflows published in
        public GitHub repositories, run by {LEGAL_CONTROLLER_NAME}. By using it you agree to these
        terms. How personal data is handled is explained in the{' '}
        <Link to="/privacy">privacy policy</Link>.
      </p>

      <h2>The content belongs to its authors</h2>
      <p>
        Skillverse does not own the agents, skills and workflows it lists. They are found
        automatically in public repositories and remain the property of their authors, under the
        licenses those authors chose. Check a repository&apos;s license before you reuse its
        content. Skillverse links each item to its source on GitHub.
      </p>

      <h2>Use at your own risk</h2>
      <p>
        Listed items are third-party code and instructions that Skillverse does not review. They can
        be outdated, wrong or unsafe. Read what an agent, skill or workflow does before you install
        or run it. Skillverse is provided &quot;as is&quot;, without any warranty, and the operator
        is not liable for damage caused by listed content or by the service being unavailable, to
        the extent the law allows.
      </p>

      <h2>Accounts</h2>
      <ul>
        <li>An account is optional: everything you can browse is available without one.</li>
        <li>You must be at least 14 years old to create an account.</li>
        <li>
          Keep your password safe: there is no password reset, because Skillverse does not ask for
          an email address.
        </li>
        <li>
          Do not use the service to break the law, attack it, overload it, scrape it aggressively,
          or impersonate others. Accounts that do may be suspended or deleted.
        </li>
        <li>
          You can delete your account at any time from <Link to="/account">your account page</Link>.
        </li>
      </ul>

      <h2>Removal requests</h2>
      <p>
        If you own a listed repository and want it removed, or think something listed infringes your
        rights, write to <ContactLink />.
      </p>

      <h2>Changes and applicable law</h2>
      <p>
        These terms may change as Skillverse evolves; the new version is published on this page with
        its date. They are governed by Italian law, without prejudice to the mandatory protections
        of the country where you live if you are a consumer.
      </p>
    </LegalDocument>
  )
}
