"""OAuth 2.0 sign-in providers.

Every provider subclasses `OAuthProvider` and lives in its own module; `registry.py` lists them.
Adding one (e.g. GitHub or Facebook) takes:

1. a module here with a subclass that sets the endpoints and scopes and implements
   `fetch_profile` (turning the provider's user info into an `OAuthProfile`);
2. its client id and secret in `Settings` (and `backend/.env.example`);
3. one entry in `registry.build_oauth_providers`.

The API, the service and the web app pick it up from there: the web app lists the configured
providers from `GET /api/v1/auth/providers`.
"""
