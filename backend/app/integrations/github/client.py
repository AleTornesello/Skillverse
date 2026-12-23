"""Async GitHub REST client used by the indexer. It only reads public data.

It stays within GitHub's limits
(https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api):

- primary: 5,000 calls an hour with a token, and 10 code searches a minute. Every response tells how
  many are left (`X-RateLimit-Remaining`), and the client stops before spending the last ones;
- secondary: among others, 900 calls a minute. GitHub does not tell how many are left, so calls can
  be spaced out with `min_request_interval`.

When GitHub still refuses a call, the client waits as long as it asks before retrying, up to a
configured maximum.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.integrations.github.models import (
    GitHubBranch,
    GitHubCodeSearchPage,
    GitHubCommit,
    GitHubRepository,
    GitHubTree,
)

logger = logging.getLogger(__name__)

_API_VERSION = "2022-11-28"
_MAX_ATTEMPTS = 3
# Code search has its own quota (10 calls a minute), so its reset is never further away than this.
_SEARCH_RESET_SECONDS = 61.0

# Wait after hitting a secondary limit when GitHub does not say how long; doubles on each retry.
_SECONDARY_LIMIT_SECONDS = 60.0

type Sleep = Callable[[float], Awaitable[None]]


class GitHubError(Exception):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class GitHubNotFoundError(GitHubError):
    pass


class GitHubRateLimitError(GitHubError):
    """The quota is exhausted for longer than the client is willing to wait."""


@dataclass(frozen=True)
class _Quota:
    """What GitHub last said is left of a primary limit."""

    remaining: int
    resets_at: float


def _quota_name(code_search: bool) -> str:
    return "code_search" if code_search else "core"


def _quote_path(path: str) -> str:
    return quote(path, safe="/")


class GitHubClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        *,
        max_backoff_seconds: float = 120.0,
        # Calls of the hourly quota left unspent, for others using the same token.
        reserve: int = 0,
        # Least time between the starts of two calls.
        min_request_interval: float = 0.0,
        sleep: Sleep = asyncio.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._http = http
        self._max_backoff = max_backoff_seconds
        self._reserve = reserve
        self._min_interval = min_request_interval
        self._sleep = sleep
        self._clock = clock
        self._next_request_at = 0.0
        # Code search has a quota of its own; every other call shares the hourly one.
        self._core_quota: _Quota | None = None
        self._search_quota: _Quota | None = None
        self.requests_sent = 0

    @staticmethod
    def create_http_client(base_url: str, token: str | None) -> httpx.AsyncClient:
        """Without a token, calls are anonymous (lower rate limit; code search is refused)."""
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _API_VERSION,
            "User-Agent": "skillverse-indexer",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return httpx.AsyncClient(
            base_url=base_url,
            headers=headers,
            timeout=httpx.Timeout(30.0),
            follow_redirects=True,
        )

    async def search_code(
        self, query: str, *, page: int, per_page: int = 100
    ) -> GitHubCodeSearchPage:
        response = await self._request(
            "/search/code",
            params={"q": query, "page": page, "per_page": per_page},
            # A scan that reads many pages outlasts the quota even when the configured wait is
            # short, and would otherwise lose everything it found.
            max_backoff=max(self._max_backoff, _SEARCH_RESET_SECONDS),
            code_search=True,
        )
        return GitHubCodeSearchPage.model_validate(response.json())

    async def get_repository(self, full_name: str) -> GitHubRepository:
        response = await self._request(f"/repos/{full_name}")
        return GitHubRepository.model_validate(response.json())

    async def get_branch(self, full_name: str, branch: str) -> GitHubBranch:
        response = await self._request(f"/repos/{full_name}/branches/{quote(branch, safe='')}")
        return GitHubBranch.model_validate(response.json())

    async def get_tree(self, full_name: str, sha: str) -> GitHubTree:
        response = await self._request(
            f"/repos/{full_name}/git/trees/{sha}", params={"recursive": "1"}
        )
        return GitHubTree.model_validate(response.json())

    async def get_file_text(self, full_name: str, path: str, ref: str) -> str:
        content = await self.get_file_bytes(full_name, path, ref)
        return content.decode("utf-8", errors="replace")

    async def get_file_bytes(self, full_name: str, path: str, ref: str) -> bytes:
        response = await self._request(
            f"/repos/{full_name}/contents/{_quote_path(path)}",
            params={"ref": ref},
            headers={"Accept": "application/vnd.github.raw+json"},
        )
        return response.content

    async def get_last_commit_date(self, full_name: str, path: str, ref: str) -> datetime | None:
        """When the last commit touching `path` (up to `ref`) was made, or `None` if none did."""
        response = await self._request(
            f"/repos/{full_name}/commits", params={"path": path, "sha": ref, "per_page": 1}
        )
        commits = [GitHubCommit.model_validate(entry) for entry in response.json()]
        return commits[0].commit.committer.date if commits else None

    async def _request(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        max_backoff: float | None = None,
        code_search: bool = False,
    ) -> httpx.Response:
        max_backoff = self._max_backoff if max_backoff is None else max_backoff
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            await self._wait_for_quota(max_backoff, code_search=code_search)
            await self._pace()
            self.requests_sent += 1
            response = await self._http.get(url, params=params, headers=headers)
            wait = self._backoff_seconds(response, attempt)
            if wait is None:
                break
            if wait > max_backoff or attempt == _MAX_ATTEMPTS:
                raise GitHubRateLimitError(
                    f"GitHub rate limit hit (retry in {wait:.0f}s)", response.status_code
                )
            logger.warning(
                "github rate limited, backing off",
                extra={
                    "quota": _quota_name(code_search),
                    "github_status": response.status_code,
                    "attempt": attempt,
                    "wait_seconds": round(wait),
                },
            )
            await self._sleep(wait)

        self._store_quota(self._read_quota(response), code_search=code_search)
        if response.status_code == httpx.codes.NOT_FOUND:
            raise GitHubNotFoundError(f"GitHub resource not found: {url}", response.status_code)
        if response.is_error:
            raise GitHubError(
                f"GitHub request failed with status {response.status_code}", response.status_code
            )
        return response

    async def _pace(self) -> None:
        """Wait until `min_request_interval` has passed since the previous call started."""
        now = self._clock()
        # A wait never exceeds the interval, even if the system clock is moved back.
        wait = min(self._next_request_at - now, self._min_interval)
        if wait > 0:
            await self._sleep(wait)
        self._next_request_at = now + max(wait, 0.0) + self._min_interval

    async def _wait_for_quota(self, max_backoff: float, *, code_search: bool) -> None:
        """Before a call, wait for the quota to reset if only the reserve is left of it."""
        quota = self._search_quota if code_search else self._core_quota
        reserve = 0 if code_search else self._reserve
        if quota is None or quota.remaining > reserve or quota.resets_at <= self._clock():
            return
        wait = quota.resets_at - self._clock() + 1.0
        if wait > max_backoff:
            raise GitHubRateLimitError(
                f"GitHub rate limit almost reached: {quota.remaining} calls left, "
                f"{reserve} kept in reserve (resets in {wait:.0f}s)"
            )
        logger.info(
            "github quota used up, waiting for reset",
            extra={"quota": _quota_name(code_search), "wait_seconds": round(wait)},
        )
        await self._sleep(wait)
        self._store_quota(None, code_search=code_search)

    def _store_quota(self, quota: _Quota | None, *, code_search: bool) -> None:
        if code_search:
            self._search_quota = quota
        else:
            self._core_quota = quota

    def _read_quota(self, response: httpx.Response) -> _Quota | None:
        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining is None or not remaining.isdigit():
            return None
        return _Quota(remaining=int(remaining), resets_at=self._reset_time(response))

    def _backoff_seconds(self, response: httpx.Response, attempt: int) -> float | None:
        """How long to wait before retrying, or `None` if the response is not rate limited."""
        if response.status_code not in (httpx.codes.FORBIDDEN, httpx.codes.TOO_MANY_REQUESTS):
            return None
        retry_after = response.headers.get("Retry-After")
        if retry_after is not None and retry_after.isdigit():
            return float(retry_after)
        if response.headers.get("X-RateLimit-Remaining") == "0":
            return max(self._reset_time(response) - self._clock(), 0.0) + 1.0
        # A secondary limit may come as a 403 that only its message tells from a forbidden
        # resource, which is not retried.
        if (
            response.status_code == httpx.codes.TOO_MANY_REQUESTS
            or "rate limit" in response.text.lower()
        ):
            return _SECONDARY_LIMIT_SECONDS * 2.0 ** (attempt - 1)
        return None

    def _reset_time(self, response: httpx.Response) -> float:
        reset = response.headers.get("X-RateLimit-Reset")
        if reset is None or not reset.isdigit():
            return self._clock() + 60.0
        return float(reset)
