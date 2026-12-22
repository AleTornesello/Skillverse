from datetime import UTC, datetime

import httpx
import pytest
import respx

from app.integrations.github.client import (
    GitHubClient,
    GitHubError,
    GitHubNotFoundError,
    GitHubRateLimitError,
)

BASE = "https://api.github.test"


class RecordingSleep:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


@pytest.fixture
def sleep() -> RecordingSleep:
    return RecordingSleep()


@pytest.fixture
async def github(sleep: RecordingSleep) -> GitHubClient:
    http = GitHubClient.create_http_client(BASE, "test-token")
    return GitHubClient(http, max_backoff_seconds=120, sleep=sleep, clock=lambda: 1_000.0)


@respx.mock
async def test_search_code_sends_query_and_token(github: GitHubClient) -> None:
    route = respx.get(f"{BASE}/search/code").mock(
        return_value=httpx.Response(
            200,
            json={
                "total_count": 1,
                "items": [
                    {
                        "path": ".claude/agents/a.md",
                        "repository": {"full_name": "o/r", "private": False},
                    }
                ],
            },
        )
    )

    page = await github.search_code("path:.claude/agents", page=2)

    request = route.calls.last.request
    assert request.url.params["q"] == "path:.claude/agents"
    assert request.url.params["page"] == "2"
    assert request.headers["Authorization"] == "Bearer test-token"
    assert page.items[0].repository.full_name == "o/r"


@respx.mock
async def test_get_file_text_requests_raw_content(github: GitHubClient) -> None:
    route = respx.get(f"{BASE}/repos/o/r/contents/dir%20x/SKILL.md").mock(
        return_value=httpx.Response(200, content=b"# Skill")
    )

    text = await github.get_file_text("o/r", "dir x/SKILL.md", "abc")

    assert text == "# Skill"
    assert route.calls.last.request.headers["Accept"] == "application/vnd.github.raw+json"
    assert route.calls.last.request.url.params["ref"] == "abc"


@respx.mock
async def test_get_last_commit_date_reads_the_newest_commit_on_the_path(
    github: GitHubClient,
) -> None:
    route = respx.get(f"{BASE}/repos/o/r/commits").mock(
        return_value=httpx.Response(
            200,
            json=[{"sha": "c1", "commit": {"committer": {"date": "2026-05-06T07:08:09Z"}}}],
        )
    )

    date = await github.get_last_commit_date("o/r", "dir x/SKILL.md", "abc")

    assert date == datetime(2026, 5, 6, 7, 8, 9, tzinfo=UTC)
    params = route.calls.last.request.url.params
    assert (params["path"], params["sha"], params["per_page"]) == ("dir x/SKILL.md", "abc", "1")


@respx.mock
async def test_get_last_commit_date_without_commits_is_none(github: GitHubClient) -> None:
    respx.get(f"{BASE}/repos/o/r/commits").mock(return_value=httpx.Response(200, json=[]))

    assert await github.get_last_commit_date("o/r", "x.md", "abc") is None


@respx.mock
async def test_not_found_raises(github: GitHubClient) -> None:
    respx.get(f"{BASE}/repos/o/missing").mock(return_value=httpx.Response(404))

    with pytest.raises(GitHubNotFoundError):
        await github.get_repository("o/missing")


@respx.mock
async def test_server_error_raises(github: GitHubClient) -> None:
    respx.get(f"{BASE}/repos/o/r").mock(return_value=httpx.Response(502))

    with pytest.raises(GitHubError) as info:
        await github.get_repository("o/r")
    assert info.value.status_code == 502


@respx.mock
async def test_retry_after_is_respected(github: GitHubClient, sleep: RecordingSleep) -> None:
    respx.get(f"{BASE}/repos/o/r/branches/main").mock(
        side_effect=[
            httpx.Response(403, headers={"Retry-After": "7"}),
            httpx.Response(200, json={"name": "main", "commit": {"sha": "abc"}}),
        ]
    )

    branch = await github.get_branch("o/r", "main")

    assert branch.commit.sha == "abc"
    assert sleep.calls == [7.0]


@respx.mock
async def test_long_rate_limit_stops_instead_of_waiting(
    github: GitHubClient, sleep: RecordingSleep
) -> None:
    respx.get(f"{BASE}/repos/o/r").mock(
        return_value=httpx.Response(
            403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "5000"}
        )
    )

    with pytest.raises(GitHubRateLimitError):
        await github.get_repository("o/r")
    assert sleep.calls == []


@respx.mock
async def test_exhausted_quota_waits_for_reset(github: GitHubClient, sleep: RecordingSleep) -> None:
    respx.get(f"{BASE}/repos/o/r/git/trees/abc").mock(
        return_value=httpx.Response(
            200,
            json={"sha": "abc", "tree": []},
            headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1030"},
        )
    )

    await github.get_tree("o/r", "abc")

    assert sleep.calls == [31.0]


@respx.mock
async def test_plain_forbidden_is_not_retried(github: GitHubClient) -> None:
    route = respx.get(f"{BASE}/repos/o/r").mock(return_value=httpx.Response(403))

    with pytest.raises(GitHubError):
        await github.get_repository("o/r")
    assert route.call_count == 1


@respx.mock
async def test_get_file_bytes_keeps_binary_content(github: GitHubClient) -> None:
    respx.get(f"{BASE}/repos/o/r/contents/logo.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG\xff")
    )

    assert await github.get_file_bytes("o/r", "logo.png", "abc") == b"\x89PNG\xff"


@respx.mock
async def test_client_without_token_sends_no_authorization() -> None:
    route = respx.get(f"{BASE}/repos/o/r").mock(return_value=httpx.Response(200, json={}))
    http = GitHubClient.create_http_client(BASE, None)

    await http.get("/repos/o/r")
    await http.aclose()

    assert "Authorization" not in route.calls.last.request.headers


@respx.mock
async def test_search_waits_for_its_own_quota_even_with_a_short_backoff(
    sleep: RecordingSleep,
) -> None:
    exhausted = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1060"}
    respx.get(f"{BASE}/search/code").mock(
        return_value=httpx.Response(200, headers=exhausted, json={"total_count": 0, "items": []})
    )
    respx.get(f"{BASE}/repos/o/r").mock(return_value=httpx.Response(403, headers=exhausted))
    http = GitHubClient.create_http_client(BASE, "test-token")
    client = GitHubClient(http, max_backoff_seconds=30, sleep=sleep, clock=lambda: 1_000.0)

    await client.search_code("q", page=1)

    assert sleep.calls == [61.0]
    with pytest.raises(GitHubRateLimitError):
        await client.get_repository("o/r")
