"""Accounts: sign-up, sign-in (password or OAuth provider), sign-out and the current user.

Sign-in is optional: browsing needs none. User-only endpoints depend on `RequiredUserDep`
(see `app.api.dependencies.require_user`). The session lives in an HttpOnly cookie, so the web
app never handles the token.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.api.dependencies import (
    SESSION_COOKIE,
    AuthServiceDep,
    RequiredUserDep,
    SettingsDep,
    SiteUrlDep,
    require_permission,
)
from app.core.config import Settings
from app.core.errors import NotFoundError, OAuthError
from app.core.permissions import Permission
from app.models.auth import AuthProvidersRead, LoginRequest, UserCreate, UserRead
from app.models.errors import ErrorResponse
from app.services.auth import OAUTH_STATE_TTL_SECONDS, SignedIn

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

OAUTH_PATH = "/api/v1/auth/oauth"
# Short-lived cookie carrying the signed OAuth state (and PKCE verifier) to the callback.
OAUTH_STATE_COOKIE = "skillverse_oauth"
# Where the web app shows sign-in errors.
LOGIN_PAGE = "/login"


def _set_session_cookie(response: Response, signed_in: SignedIn, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        signed_in.token,
        max_age=settings.auth_session_days * 24 * 3600,
        path="/",
        httponly=True,
        secure=settings.auth_cookie_secure,
        # Lax: sent on top-level navigations (the OAuth callback), not on cross-site requests.
        samesite="lax",
    )


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account with a username and password, and sign in",
    operation_id="register",
    responses={
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def register(
    data: UserCreate, response: Response, service: AuthServiceDep, settings: SettingsDep
) -> UserRead:
    signed_in = await service.register(data)
    _set_session_cookie(response, signed_in, settings)
    _no_store(response)
    return signed_in.user


@router.post(
    "/login",
    response_model=UserRead,
    summary="Sign in with a username and password",
    operation_id="login",
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def login(
    data: LoginRequest, response: Response, service: AuthServiceDep, settings: SettingsDep
) -> UserRead:
    signed_in = await service.sign_in(data)
    _set_session_cookie(response, signed_in, settings)
    _no_store(response)
    return signed_in.user


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out (ends the current session)",
    operation_id="logout",
)
async def logout(request: Request, service: AuthServiceDep, settings: SettingsDep) -> Response:
    await service.sign_out(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="lax"
    )
    return response


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the signed-in user",
    description="Answers 401 to anonymous visitors.",
    operation_id="get_current_user",
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def me(user: RequiredUserDep, response: Response) -> UserRead:
    _no_store(response)
    return user


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete the signed-in user's account",
    description="Erases the account and ends all of its sessions. Cannot be undone.",
    operation_id="delete_current_user",
    dependencies=[Depends(require_permission(Permission.ACCOUNT_DELETE))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
    },
)
async def delete_me(
    user: RequiredUserDep, service: AuthServiceDep, settings: SettingsDep
) -> Response:
    await service.delete_account(user.id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="lax"
    )
    return response


@router.get(
    "/providers",
    response_model=AuthProvidersRead,
    summary="List the OAuth providers offered for sign-in",
    operation_id="list_auth_providers",
)
async def providers(service: AuthServiceDep) -> AuthProvidersRead:
    return AuthProvidersRead(items=service.providers())


def _callback_url(base_url: str, provider: str) -> str:
    return f"{base_url}{OAUTH_PATH}/{provider}/callback"


def _login_error(code: str) -> RedirectResponse:
    response = RedirectResponse(f"{LOGIN_PAGE}?error={code}", status.HTTP_303_SEE_OTHER)
    response.delete_cookie(OAUTH_STATE_COOKIE, path=OAUTH_PATH)
    return response


@router.get(
    "/oauth/{provider}/authorize",
    response_class=RedirectResponse,
    status_code=status.HTTP_303_SEE_OTHER,
    summary="Start signing in with an OAuth provider (navigate the browser here)",
    operation_id="start_oauth",
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def authorize(
    provider: str,
    service: AuthServiceDep,
    settings: SettingsDep,
    base_url: SiteUrlDep,
    next_path: Annotated[
        str | None, Query(alias="next", description="Path to return to after sign-in")
    ] = None,
) -> RedirectResponse:
    start = service.start_oauth(
        provider, redirect_uri=_callback_url(base_url, provider), next_path=next_path
    )
    response = RedirectResponse(start.authorization_url, status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        start.state_cookie,
        max_age=OAUTH_STATE_TTL_SECONDS,
        path=OAUTH_PATH,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
    )
    return response


@router.get(
    "/oauth/{provider}/callback",
    response_class=RedirectResponse,
    status_code=status.HTTP_303_SEE_OTHER,
    summary="Where the OAuth provider sends the browser back (not called by the web app)",
    operation_id="finish_oauth",
)
async def callback(
    provider: str,
    request: Request,
    service: AuthServiceDep,
    settings: SettingsDep,
    base_url: SiteUrlDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    if error is not None or code is None or state is None:
        # `access_denied` when the visitor cancelled at the provider.
        if error == "access_denied":
            return _login_error("oauth_cancelled")
        logger.warning("oauth callback without a sign-in", extra={"refused": error is not None})
        return _login_error("oauth_failed")
    try:
        signed_in, next_path = await service.finish_oauth(
            provider,
            code=code,
            state=state,
            state_cookie=request.cookies.get(OAUTH_STATE_COOKIE),
            redirect_uri=_callback_url(base_url, provider),
        )
    except NotFoundError:
        # The provider is whatever the address said, so it is not logged.
        logger.warning("oauth sign-in with an unknown provider")
        return _login_error("oauth_failed")
    except OAuthError as exc:
        logger.warning("oauth sign-in failed", extra={"provider": provider, "reason": exc.message})
        return _login_error("oauth_failed")
    response = RedirectResponse(next_path, status.HTTP_303_SEE_OTHER)
    response.delete_cookie(OAUTH_STATE_COOKIE, path=OAUTH_PATH)
    _set_session_cookie(response, signed_in, settings)
    return response
