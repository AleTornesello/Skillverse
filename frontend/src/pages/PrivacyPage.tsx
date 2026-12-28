import { Link } from 'react-router'

import { ContactLink } from '../features/legal/ContactLink'
import { LegalDocument } from '../features/legal/LegalDocument'
import { LEGAL_CONTROLLER_NAME } from '../lib/legal'
import { PRIVACY_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

export function PrivacyPage() {
  usePageMeta(PRIVACY_META)

  return (
    <LegalDocument title="Privacy policy">
      <p>
        This policy explains what personal data Skillverse processes, why, and what rights you have,
        as required by the EU General Data Protection Regulation (GDPR, Regulation (EU) 2016/679)
        and the Italian privacy code (Legislative Decree 196/2003).
      </p>

      <h2>Who is responsible</h2>
      <p>
        The data controller is {LEGAL_CONTROLLER_NAME}, who runs Skillverse as an individual. For
        any request about your data, write to <ContactLink />.
      </p>

      <h2>Browsing without an account</h2>
      <p>
        You can browse Skillverse without an account. When you do, the site does not profile you and
        uses no analytics, advertising or tracking cookies. To deliver the pages, the hosting
        provider records technical data such as your IP address, browser and the pages requested in
        short-lived server logs. They are used only to run the service, keep it secure and fix
        errors, on the basis of the operator&apos;s legitimate interest (GDPR art. 6(1)(f)).
      </p>

      <h2>If you report an item</h2>
      <p>
        You can report a problem with an agent, skill or workflow without an account. Skillverse
        stores the reason you pick, the details you write and the date; please do not put personal
        data in the details. If you are signed in, the report is linked to your account. To stop
        abuse, your IP address is turned into a scrambled code (a keyed hash) that counts how many
        reports it sent in the last hour. The code is not stored with the report. This rests on the
        operator&apos;s legitimate interest in keeping the catalog safe (GDPR art. 6(1)(f)).
      </p>

      <h2>If you create an account</h2>
      <p>Creating an account is optional. If you do, Skillverse stores:</p>
      <ul>
        <li>
          your username, your role (user or admin) and the date the account was created and last
          used;
        </li>
        <li>
          your password, only as a salted, one-way hash (scrypt): nobody, including the operator,
          can read it;
        </li>
        <li>
          if you sign in with a provider such as Google: the provider&apos;s identifier for your
          account, your name, your email address and your profile picture, as the provider shares
          them;
        </li>
        <li>your active sign-in sessions, stored as hashes of a random token;</li>
        <li>the skills, agents and workflows you save as favorites, and when you saved them.</li>
      </ul>
      <p>
        This data is used only to sign you in and to provide the features that need an account, on
        the basis of the agreement you enter by creating it (GDPR art. 6(1)(b)). It is never sold,
        shared for marketing or used to profile you.
      </p>

      <h2>How long data is kept</h2>
      <ul>
        <li>Your account and your favorites are kept until you delete them.</li>
        <li>
          Reports sent while signed in are deleted with your account. Reports sent without an
          account are kept as long as they help review the catalog.
        </li>
        <li>
          The scrambled code of your IP address is deleted automatically shortly after the hour it
          counts ends.
        </li>
        <li>
          A sign-in session ends when you sign out, or after 30 days at the latest, and is then
          deleted.
        </li>
        <li>Server logs are kept for the short period set by the hosting provider.</li>
      </ul>

      <h2>Cookies and local storage</h2>
      <p>Skillverse uses only what it needs to work, so it does not ask for consent:</p>
      <ul>
        <li>
          <code>skillverse_session</code>: keeps you signed in. Set only when you sign in; expires
          after 30 days or when you sign out.
        </li>
        <li>
          <code>skillverse_oauth</code>: protects a sign-in with Google (or another provider) from
          forgery. Lasts at most 10 minutes.
        </li>
        <li>
          Your theme choice (light or dark) is saved in your browser&apos;s local storage and is
          never sent to the server.
        </li>
      </ul>
      <p>
        These are technical cookies, exempt from consent under the Italian Data Protection
        Authority&apos;s guidelines on cookies (June 2021). If analytics or other optional cookies
        are ever added, Skillverse will ask for your consent first.
      </p>

      <h2>Who processes the data</h2>
      <p>The operator relies on these providers, which process data on its behalf:</p>
      <ul>
        <li>Vercel Inc. (hosting and server logs);</li>
        <li>MongoDB Inc., through MongoDB Atlas (database);</li>
        <li>Google LLC, only if you choose to sign in with Google.</li>
      </ul>
      <p>
        Some of them may process data in the United States. Those transfers rely on the EU-US Data
        Privacy Framework or on the European Commission&apos;s standard contractual clauses.
      </p>

      <h2>Data published on GitHub</h2>
      <p>
        Skillverse lists agents, skills and workflows from public GitHub repositories, together with
        the repository and owner names GitHub makes public. They are shown to help people find these
        projects, on the basis of legitimate interest. If you own a repository and want it removed
        from Skillverse, write to <ContactLink />.
      </p>

      <h2>Your rights</h2>
      <p>
        You can ask to access, correct, delete or export your data, to restrict or object to its
        processing, by writing to <ContactLink />. You can delete your account yourself at any time
        from <Link to="/account">your account page</Link>. You also have the right to lodge a
        complaint with the Italian Data Protection Authority (
        <a href="https://www.garanteprivacy.it" target="_blank" rel="noreferrer noopener">
          Garante per la protezione dei dati personali
        </a>
        ) or the authority of the EU country where you live.
      </p>

      <h2>Changes</h2>
      <p>
        If this policy changes, the new version is published on this page with its date. See also
        the <Link to="/terms">terms of use</Link>.
      </p>
    </LegalDocument>
  )
}
