"""`run_scan` wiring: the settings reach the GitHub client and the indexer, the client is closed."""

from typing import Any

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import ScanNotConfiguredError
from app.models.catalog import ItemKind
from app.models.index_job import IndexJobStatus
from app.services import scan

DB: Any = object()


class FakeHttp:
    def __init__(self, url: str, token: str) -> None:
        self.args = (url, token)
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class FakeGitHub:
    http: FakeHttp | None = None

    def __init__(self, http: FakeHttp, **options: float) -> None:
        self.http_client = http
        self.options = options

    @staticmethod
    def create_http_client(url: str, token: str) -> FakeHttp:
        FakeGitHub.http = FakeHttp(url, token)
        return FakeGitHub.http


class FakeRepository:
    def __init__(self, *args: object) -> None:
        self.args = args


class FakeIndexer:
    created: "FakeIndexer | None" = None
    fail = False

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.forced: list[bool] = []
        FakeIndexer.created = self

    async def run(self, *, force: bool) -> IndexJobStatus:
        self.forced.append(force)
        if FakeIndexer.fail:
            raise RuntimeError("scan crashed")
        return IndexJobStatus.PARTIAL


@pytest.fixture(autouse=True)
def fakes(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeGitHub.http = None
    FakeIndexer.created = None
    FakeIndexer.fail = False
    monkeypatch.setattr(scan, "GitHubClient", FakeGitHub)
    monkeypatch.setattr(scan, "IndexerService", FakeIndexer)
    for name in ["ItemRepository", "SourceRepositoryRepository", "IndexJobRepository"]:
        monkeypatch.setattr(scan, name, FakeRepository)


@pytest.fixture
def configured(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "github_token": SecretStr("token-1"),
            "github_api_url": "https://api.github.test",
            "github_max_backoff_seconds": 7.0,
            "github_rate_limit_reserve": 40,
            "github_scan_queries": ["filename:SKILL.md"],
            "github_search_max_pages": 2,
            "github_max_repositories_per_scan": 5,
            "github_max_file_bytes": 1234,
            "github_scan_time_budget_seconds": 30.0,
        }
    )


@pytest.mark.parametrize("token", [None, SecretStr("")])
async def test_scan_needs_a_github_token(settings: Settings, token: SecretStr | None) -> None:
    unconfigured = settings.model_copy(update={"github_token": token})

    with pytest.raises(ScanNotConfiguredError) as error:
        await scan.run_scan(DB, unconfigured, force=False)

    assert error.value.message == (
        "GITHUB_TOKEN is required: GitHub code search rejects anonymous calls"
    )
    assert FakeGitHub.http is None


@pytest.mark.parametrize("force", [True, False])
async def test_scan_runs_the_indexer_with_the_settings(configured: Settings, force: bool) -> None:
    status = await scan.run_scan(DB, configured, force=force)

    assert status is IndexJobStatus.PARTIAL
    indexer = FakeIndexer.created
    assert indexer is not None
    assert indexer.forced == [force]
    http = FakeGitHub.http
    assert http is not None
    assert http.args == ("https://api.github.test", "token-1")
    assert http.closed
    kwargs = indexer.kwargs
    github = kwargs["github"]
    assert github.http_client is http
    assert github.options == {
        "max_backoff_seconds": 7.0,
        "reserve": 40,
        "min_request_interval": pytest.approx(60 / 450),
    }
    assert {kind: repo.args for kind, repo in kwargs["items"].items()} == {
        kind: (DB, kind) for kind in ItemKind
    }
    assert kwargs["repositories"].args == (DB,)
    assert kwargs["jobs"].args == (DB,)
    assert kwargs["options"] == scan.IndexerOptions(
        queries=["filename:SKILL.md"],
        search_max_pages=2,
        max_repositories=5,
        max_file_bytes=1234,
        time_budget_seconds=30.0,
        search_page_size=50,
        search_start_page=None,
        search_queries=None,
    )


async def test_scan_searches_the_selected_queries(configured: Settings) -> None:
    settings = configured.model_copy(update={"github_scan_queries": ["q0", "q1", "q2"]})

    await scan.run_scan(
        DB, settings, force=False, search=scan.SearchRange(queries=frozenset({2, 0}))
    )

    assert FakeIndexer.created is not None
    options = FakeIndexer.created.kwargs["options"]
    assert options.search_queries == ["q0", "q2"]
    # Every query still decides which files are indexed.
    assert options.queries == ["q0", "q1", "q2"]


async def test_scan_search_range_overrides_the_settings(configured: Settings) -> None:
    search = scan.SearchRange(start_page=3, pages=4, page_size=100)

    await scan.run_scan(DB, configured, force=False, search=search)

    assert FakeIndexer.created is not None
    options = FakeIndexer.created.kwargs["options"]
    assert (options.search_start_page, options.search_max_pages, options.search_page_size) == (
        3,
        4,
        100,
    )


async def test_scan_closes_the_github_client_when_it_fails(configured: Settings) -> None:
    FakeIndexer.fail = True

    with pytest.raises(RuntimeError):
        await scan.run_scan(DB, configured, force=False)

    assert FakeGitHub.http is not None
    assert FakeGitHub.http.closed
