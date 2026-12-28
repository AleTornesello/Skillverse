from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

import app.api.index_jobs
from app.api.dependencies import (
    get_current_user,
    get_index_job_service,
    get_scan_query_service,
)
from app.core.config import Settings
from app.core.errors import ScanRunningError
from app.core.permissions import Role, permissions_of
from app.main import create_app
from app.models.auth import UserRead
from app.models.index_job import (
    IndexJobDocument,
    IndexJobStats,
    IndexJobStatus,
    QueryTrace,
    QueryTraceStatus,
    ScanProgress,
    SearchParams,
)
from app.services.index_jobs import IndexJobService
from app.services.scan import SearchRange
from app.services.scan_queries import ScanQueryService
from tests.fakes import FakeIndexJobRepository, FakeScanQueryRepository

SECRET = "s3cret-value-for-tests"  # noqa: S105
AUTH = {"Authorization": f"Bearer {SECRET}"}


class ScanSpy:
    def __init__(self, result: IndexJobStatus = IndexJobStatus.SUCCEEDED) -> None:
        self.result = result
        self.calls: list[bool] = []
        self.searches: list[SearchRange] = []

    async def __call__(
        self, _db: object, _settings: Settings, *, force: bool, search: SearchRange
    ) -> IndexJobStatus:
        self.calls.append(force)
        self.searches.append(search)
        return self.result


@pytest.fixture
def scan(monkeypatch: pytest.MonkeyPatch) -> ScanSpy:
    spy = ScanSpy()
    monkeypatch.setattr(app.api.index_jobs, "run_scan", spy)
    return spy


@pytest.fixture
def scan_queries() -> FakeScanQueryRepository:
    """`q0` to `q2`, and `q3`, which is disabled."""
    repository = FakeScanQueryRepository("path:.claude/agents", "filename:SKILL.md", "x", "off")
    repository.rows[3] = repository.rows[3].model_copy(update={"enabled": False})
    return repository


def app_with(settings: Settings, scan_queries: FakeScanQueryRepository) -> FastAPI:
    app = create_app(settings)
    app.dependency_overrides[get_scan_query_service] = lambda: ScanQueryService(
        scan_queries  # type: ignore[arg-type]
    )
    return app


@pytest.fixture
def cron_client(settings: Settings, scan_queries: FakeScanQueryRepository) -> Iterator[TestClient]:
    configured = settings.model_copy(
        update={"cron_secret": SecretStr(SECRET), "github_token": SecretStr("token")}
    )
    with TestClient(app_with(configured, scan_queries)) as test_client:
        yield test_client


def test_run_index_job_runs_a_scan(cron_client: TestClient, scan: ScanSpy) -> None:
    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"status": "succeeded"}
    assert scan.calls == [False]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", SearchRange()),
        ("?pages=10", SearchRange(pages=10)),
        ("?start_page=20", SearchRange(start_page=20)),
        ("?start_page=10&pages=1&page_size=100", SearchRange(10, 1, 100)),
        ("?queries=q0", SearchRange(queries=frozenset({"q0"}))),
        ("?queries=q2&queries=q0&queries=q2", SearchRange(queries=frozenset({"q0", "q2"}))),
    ],
)
def test_run_index_job_takes_a_search_range(
    cron_client: TestClient, scan: ScanSpy, query: str, expected: SearchRange
) -> None:
    response = cron_client.post(f"/api/v1/index-jobs{query}", headers=AUTH)

    assert response.status_code == 200
    assert scan.searches == [expected]


@pytest.mark.parametrize(
    "query",
    [
        "start_page=0",
        "pages=0",
        "pages=11",
        "page_size=0",
        "page_size=101",
        "pages=many",
        # Past the 1,000 results GitHub returns.
        "start_page=21",
        "start_page=11&page_size=100",
        # Disabled.
        "queries=q3",
        "queries=q0&queries=q3",
        "queries=unknown",
        "queries=",
    ],
)
def test_run_index_job_rejects_bad_search_ranges(
    cron_client: TestClient, scan: ScanSpy, query: str
) -> None:
    response = cron_client.post(f"/api/v1/index-jobs?{query}", headers=AUTH)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert scan.calls == []


def test_run_index_job_reports_partial_scans(cron_client: TestClient, scan: ScanSpy) -> None:
    scan.result = IndexJobStatus.PARTIAL

    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"status": "partial"}


def test_run_index_job_maps_failed_scans_to_bad_gateway(
    cron_client: TestClient, scan: ScanSpy
) -> None:
    scan.result = IndexJobStatus.FAILED

    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "scan_failed"


@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": SECRET}]
)
def test_run_index_job_rejects_bad_credentials(
    cron_client: TestClient, scan: ScanSpy, headers: dict[str, str]
) -> None:
    response = cron_client.post("/api/v1/index-jobs", headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert scan.calls == []


def test_run_index_job_is_disabled_without_cron_secret(client: TestClient, scan: ScanSpy) -> None:
    response = client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "scan_not_configured"
    assert scan.calls == []


def test_run_index_job_without_github_token_is_unavailable(
    settings: Settings, scan_queries: FakeScanQueryRepository, scan: ScanSpy
) -> None:
    configured = settings.model_copy(update={"cron_secret": SecretStr(SECRET)})
    with TestClient(app_with(configured, scan_queries)) as client:
        response = client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "scan_not_configured"
    assert scan.calls == []


def test_run_index_job_needs_an_enabled_query(
    cron_client: TestClient, scan_queries: FakeScanQueryRepository, scan: ScanSpy
) -> None:
    scan_queries.rows = scan_queries.rows[3:]

    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 503
    assert "No scan query is enabled" in response.json()["error"]["message"]
    assert scan.calls == []


def test_the_cron_secret_does_not_list_index_jobs(cron_client: TestClient) -> None:
    response = cron_client.get("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 401


def test_unknown_index_job_route_returns_not_found(cron_client: TestClient) -> None:
    response = cron_client.post("/api/v1/index-jobs/123", headers=AUTH)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_run_index_job_is_in_openapi_schema(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()

    assert "post" in schema["paths"]["/api/v1/index-jobs"]


NOW = datetime(2026, 12, 1, tzinfo=UTC)


def job(status: IndexJobStatus, finished_hours: int | None) -> IndexJobDocument:
    started = NOW + timedelta(hours=finished_hours or 0)
    return IndexJobDocument(
        status=status,
        queries=["filename:SKILL.md"],
        stats=IndexJobStats(),
        started_at=started,
        finished_at=None if finished_hours is None else started + timedelta(minutes=5),
        created_at=started,
        updated_at=started,
    )


@pytest.fixture
def jobs() -> FakeIndexJobRepository:
    return FakeIndexJobRepository()


@pytest.fixture
def jobs_client(settings: Settings, jobs: FakeIndexJobRepository) -> Iterator[TestClient]:
    app = create_app(settings)
    app.dependency_overrides[get_index_job_service] = lambda: IndexJobService(
        jobs  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        yield test_client


async def test_latest_index_job_counts_partial_runs_and_skips_failed_ones(
    jobs_client: TestClient, jobs: FakeIndexJobRepository
) -> None:
    await jobs.create(job(IndexJobStatus.SUCCEEDED, 1))
    await jobs.create(job(IndexJobStatus.PARTIAL, 2))
    await jobs.create(job(IndexJobStatus.FAILED, 3))
    await jobs.create(job(IndexJobStatus.RUNNING, None))

    response = jobs_client.get("/api/v1/index-jobs/latest")

    assert response.status_code == 200
    assert response.json() == {
        "status": "partial",
        "started_at": "2026-12-01T02:00:00Z",
        "finished_at": "2026-12-01T02:05:00Z",
    }


async def test_latest_index_job_is_not_found_before_any_scan_finished(
    jobs_client: TestClient, jobs: FakeIndexJobRepository
) -> None:
    await jobs.create(job(IndexJobStatus.FAILED, 1))
    await jobs.create(job(IndexJobStatus.RUNNING, None))

    response = jobs_client.get("/api/v1/index-jobs/latest")

    assert response.status_code == 404
    assert response.json()["error"] == {"code": "not_found", "message": "No scan has finished yet"}


def test_latest_index_job_needs_no_credentials(jobs_client: TestClient) -> None:
    response = jobs_client.get(
        "/api/v1/index-jobs/latest", headers={"Authorization": "Bearer wrong"}
    )

    assert response.status_code == 404


def sign_in(client: TestClient, role: Role) -> None:
    user = UserRead(
        id="user-1",
        username="ada",
        display_name=None,
        avatar_url=None,
        has_password=True,
        providers=[],
        role=role,
        permissions=sorted(permissions_of(role)),
        created_at=NOW,
    )
    client.app.dependency_overrides[get_current_user] = lambda: user  # type: ignore[attr-defined]


async def test_admins_list_every_index_job_newest_first(
    jobs_client: TestClient, jobs: FakeIndexJobRepository
) -> None:
    failed = job(IndexJobStatus.FAILED, 1).model_copy(
        update={
            "error": "boom",
            "search_params": SearchParams(queries=["a"], start_page=3, pages=4, page_size=100),
            "stats": IndexJobStats(repositories_found=4, repositories_indexed=1),
            "query_traces": [
                QueryTrace(query="filename:SKILL.md", status=QueryTraceStatus.FAILED, error="boom")
            ],
            "progress": ScanProgress(pending_repositories=["acme/a", "acme/b"]),
        }
    )
    await jobs.create(failed)
    await jobs.create(job(IndexJobStatus.SUCCEEDED, 2))
    running = job(IndexJobStatus.RUNNING, None)
    await jobs.create(running.model_copy(update={"started_at": NOW + timedelta(hours=3)}))
    sign_in(jobs_client, Role.ADMIN)

    response = jobs_client.get("/api/v1/index-jobs")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["total"] == 3
    assert [row["status"] for row in body["items"]] == ["running", "succeeded", "failed"]
    assert body["items"][0]["finished_at"] is None
    assert body["items"][2] == {
        "id": "1",
        "status": "failed",
        "search_params": {"queries": ["a"], "start_page": 3, "pages": 4, "page_size": 100},
        "stats": IndexJobStats(repositories_found=4, repositories_indexed=1).model_dump(),
        "repositories_pending": 2,
        "query_traces": [
            {
                "query": "filename:SKILL.md",
                "status": "failed",
                "first_page": None,
                "pages_read": 0,
                "total_results": None,
                "repositories_found": 0,
                "error": "boom",
                "started_at": None,
                "finished_at": None,
            }
        ],
        "error": "boom",
        "started_at": "2026-12-01T01:00:00Z",
        "finished_at": "2026-12-01T01:05:00Z",
    }

    second = jobs_client.get("/api/v1/index-jobs?page=2&page_size=2").json()
    assert [row["status"] for row in second["items"]] == ["failed"]
    assert (second["total"], second["page"], second["page_size"]) == (3, 2, 2)


def test_only_admins_list_index_jobs(jobs_client: TestClient) -> None:
    assert jobs_client.get("/api/v1/index-jobs").status_code == 401

    sign_in(jobs_client, Role.USER)
    response = jobs_client.get("/api/v1/index-jobs")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_listing_index_jobs_validates_the_page(jobs_client: TestClient) -> None:
    sign_in(jobs_client, Role.ADMIN)

    assert jobs_client.get("/api/v1/index-jobs?page_size=101").status_code == 422


@pytest.fixture
def admin_client(
    settings: Settings, jobs: FakeIndexJobRepository, scan_queries: FakeScanQueryRepository
) -> Iterator[TestClient]:
    """An admin on a site that can scan GitHub, without a secret for scheduled scans."""
    configured = settings.model_copy(update={"github_token": SecretStr("token")})
    app = app_with(configured, scan_queries)
    app.dependency_overrides[get_index_job_service] = lambda: IndexJobService(
        jobs  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        sign_in(test_client, Role.ADMIN)
        yield test_client


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", SearchRange()),
        (
            "?start_page=3&pages=4&page_size=100&queries=q0&queries=q2",
            SearchRange(3, 4, 100, frozenset({"q0", "q2"})),
        ),
    ],
)
def test_admins_start_a_scan(
    admin_client: TestClient, scan: ScanSpy, query: str, expected: SearchRange
) -> None:
    response = admin_client.post(f"/api/v1/index-jobs/manual{query}")

    assert response.status_code == 202
    assert response.json() == {"status": "running"}
    assert scan.calls == [False]
    assert scan.searches == [expected]


@pytest.mark.parametrize(
    "query", ["start_page=0", "start_page=21", "pages=11", "page_size=101", "queries=q3"]
)
def test_starting_a_scan_validates_the_range(
    admin_client: TestClient, scan: ScanSpy, query: str
) -> None:
    response = admin_client.post(f"/api/v1/index-jobs/manual?{query}")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert scan.calls == []


async def test_a_scan_does_not_start_while_another_one_runs(
    admin_client: TestClient, jobs: FakeIndexJobRepository, scan: ScanSpy
) -> None:
    running = job(IndexJobStatus.RUNNING, None)
    # Killed by the host long ago: it never finished, but does not run either.
    await jobs.create(running.model_copy(update={"started_at": datetime.now(UTC) - timedelta(1)}))
    assert admin_client.post("/api/v1/index-jobs/manual").status_code == 202

    await jobs.create(running.model_copy(update={"started_at": datetime.now(UTC)}))
    response = admin_client.post("/api/v1/index-jobs/manual")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "scan_running"
    assert len(scan.calls) == 1


def test_starting_a_scan_without_github_token_is_unavailable(
    jobs_client: TestClient, scan: ScanSpy
) -> None:
    sign_in(jobs_client, Role.ADMIN)

    response = jobs_client.post("/api/v1/index-jobs/manual")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "scan_not_configured"
    assert scan.calls == []


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "/api/v1/index-jobs/manual"), ("GET", "/api/v1/index-jobs/options")],
)
def test_only_admins_start_scans(
    cron_client: TestClient, scan: ScanSpy, method: str, path: str
) -> None:
    # The secret of the scheduled scans does not replace an account.
    assert cron_client.request(method, path, headers=AUTH).status_code == 401

    sign_in(cron_client, Role.USER)
    response = cron_client.request(method, path)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert scan.calls == []


def test_scan_options_list_the_queries_and_limits(admin_client: TestClient) -> None:
    response = admin_client.get("/api/v1/index-jobs/options")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert [(query["id"], query["query"]) for query in body.pop("queries")] == [
        ("q0", "path:.claude/agents"),
        ("q1", "filename:SKILL.md"),
        ("q2", "x"),
    ]
    assert body == {
        "default_pages": 2,
        "max_pages": 10,
        "default_page_size": 50,
        "max_page_size": 100,
        "max_results": 1000,
    }


async def test_a_running_scan_blocks_another_with_a_clear_message(
    jobs: FakeIndexJobRepository,
) -> None:
    recent = job(IndexJobStatus.RUNNING, None).model_copy(
        update={"started_at": datetime.now(UTC) - timedelta(minutes=1)}
    )
    await jobs.create(recent)

    with pytest.raises(ScanRunningError) as error:
        await IndexJobService(jobs).ensure_no_scan_running()  # type: ignore[arg-type]

    assert error.value.message == "A scan is already running. Wait until it finishes"


@pytest.mark.parametrize(
    ("minutes_ago", "status"),
    [(10, IndexJobStatus.RUNNING), (1, IndexJobStatus.SUCCEEDED)],
    ids=["one the host killed long ago", "one that has finished"],
)
async def test_other_scans_do_not_block_a_new_one(
    jobs: FakeIndexJobRepository, minutes_ago: int, status: IndexJobStatus
) -> None:
    other = job(status, None).model_copy(
        update={"started_at": datetime.now(UTC) - timedelta(minutes=minutes_ago)}
    )
    await jobs.create(other)

    await IndexJobService(jobs).ensure_no_scan_running()  # type: ignore[arg-type]
