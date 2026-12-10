from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

import app.api.index_jobs
from app.core.config import Settings
from app.main import create_app
from app.models.index_job import IndexJobStatus

SECRET = "s3cret-value-for-tests"  # noqa: S105
AUTH = {"Authorization": f"Bearer {SECRET}"}


class ScanSpy:
    def __init__(self, result: IndexJobStatus = IndexJobStatus.SUCCEEDED) -> None:
        self.result = result
        self.calls: list[bool] = []

    async def __call__(self, _db: object, _settings: Settings, *, force: bool) -> IndexJobStatus:
        self.calls.append(force)
        return self.result


@pytest.fixture
def scan(monkeypatch: pytest.MonkeyPatch) -> ScanSpy:
    spy = ScanSpy()
    monkeypatch.setattr(app.api.index_jobs, "run_scan", spy)
    return spy


@pytest.fixture
def cron_client(settings: Settings) -> Iterator[TestClient]:
    configured = settings.model_copy(update={"cron_secret": SecretStr(SECRET)})
    with TestClient(create_app(configured)) as test_client:
        yield test_client


def test_run_index_job_runs_a_scan(cron_client: TestClient, scan: ScanSpy) -> None:
    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"status": "succeeded"}
    assert scan.calls == [False]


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


def test_run_index_job_without_github_token_is_unavailable(cron_client: TestClient) -> None:
    # Not patched: the real service refuses to scan because the test settings have no token.
    response = cron_client.post("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "scan_not_configured"


def test_index_jobs_cannot_be_listed(cron_client: TestClient) -> None:
    response = cron_client.get("/api/v1/index-jobs", headers=AUTH)

    assert response.status_code == 405


def test_unknown_index_job_route_returns_not_found(cron_client: TestClient) -> None:
    response = cron_client.post("/api/v1/index-jobs/123", headers=AUTH)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_run_index_job_is_in_openapi_schema(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()

    assert "post" in schema["paths"]["/api/v1/index-jobs"]
