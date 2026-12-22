"""Async GitHub REST client used by the indexer. It only reads public data.

Rate limits are respected: when GitHub reports an exhausted quota (`X-RateLimit-Remaining: 0`)
or asks to back off (`Retry-After`), the client waits before retrying, up to a configured maximum.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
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

type Sleep = Callable[[float], Awaitable[None]]


class GitHubError(Exception):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class GitHubNotFoundError(GitHubError):
    pass


class GitHubRateLimitError(GitHubError):
    """The quota is exhausted for longer than the client is willing to wait."""


def _quote_path(path: str) -> str:
    return quote(path, safe="/")


class GitHubClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        *,
        max_backoff_seconds: float = 120.0,
        sleep: Sleep = asyncio.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._http = http
        self._max_backoff = max_backoff_seconds
        self._sleep = sleep
        self._clock = clock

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
    ) -> httpx.Response:
        max_backoff = self._max_backoff if max_backoff is None else max_backoff
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            response = await self._http.get(url, params=params, headers=headers)
            wait = self._backoff_seconds(response)
            if wait is None:
                break
            if wait > max_backoff or attempt == _MAX_ATTEMPTS:
                raise GitHubRateLimitError(
                    f"GitHub rate limit hit (retry in {wait:.0f}s)", response.status_code
                )
            logger.warning("github rate limited, backing off", extra={"wait_seconds": wait})
            await self._sleep(wait)

        if response.status_code == httpx.codes.NOT_FOUND:
            raise GitHubNotFoundError(f"GitHub resource not found: {url}", response.status_code)
        if response.is_error:
            raise GitHubError(
                f"GitHub request failed with status {response.status_code}", response.status_code
            )
        await self._throttle(response, max_backoff)
        return response

    def _backoff_seconds(self, response: httpx.Response) -> float | None:
        """How long to wait before retrying, or `None` if the response is not rate limited."""
        if response.status_code not in (httpx.codes.FORBIDDEN, httpx.codes.TOO_MANY_REQUESTS):
            return None
        retry_after = response.headers.get("Retry-After")
        if retry_after is not None and retry_after.isdigit():
            return float(retry_after)
        if response.headers.get("X-RateLimit-Remaining") == "0":
            return self._seconds_until_reset(response)
        if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
            return 60.0
        return None  # A plain 403 (e.g. forbidden resource) is not retried.

    async def _throttle(self, response: httpx.Response, max_backoff: float) -> None:
        """Wait for the quota to reset when the last call used it up, instead of failing."""
        if response.headers.get("X-RateLimit-Remaining") != "0":
            return
        wait = self._seconds_until_reset(response)
        if wait > max_backoff:
            raise GitHubRateLimitError(f"GitHub rate limit exhausted (resets in {wait:.0f}s)")
        logger.info("github quota exhausted, waiting for reset", extra={"wait_seconds": wait})
        await self._sleep(wait)

    def _seconds_until_reset(self, response: httpx.Response) -> float:
        reset = response.headers.get("X-RateLimit-Reset")
        if reset is None or not reset.isdigit():
            return 60.0
        return max(float(reset) - self._clock(), 0.0) + 1.0
