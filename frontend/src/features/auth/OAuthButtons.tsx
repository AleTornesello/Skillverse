import { oauthStartUrl, useAuthProviders } from '../../api/auth'
import { ProviderIcon } from './ProviderIcon'

/**
 * "Continue with …" buttons for the social sign-in providers the server offers. Renders nothing
 * while loading, on error or when none is configured: the password form still works.
 */
export function OAuthButtons({ next }: Readonly<{ next: string }>) {
  const { data } = useAuthProviders()
  const providers = data?.items ?? []
  if (providers.length === 0) return null

  return (
    <>
      <ul className="oauth-buttons">
        {providers.map((provider) => (
          <li key={provider.name}>
            <a className="btn oauth-button" href={oauthStartUrl(provider, next)}>
              <ProviderIcon provider={provider.name} />
              Continue with {provider.label}
            </a>
          </li>
        ))}
      </ul>
      <p className="auth-divider">
        <span>or</span>
      </p>
    </>
  )
}
