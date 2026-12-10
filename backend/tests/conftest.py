from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.main
from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings() -> Settings:
    # Never point tests at a dev or prod database.
    return Settings(
        mongodb_db_name="skillverse_test", web_dist_dir=None, github_token=None, cron_secret=None
    )


@pytest.fixture(autouse=True)
def _skip_index_creation(monkeypatch: pytest.MonkeyPatch) -> None:
    """API tests replace the data layer with fakes, so startup must not need MongoDB."""

    async def no_op(*_: object) -> None:
        return None

    monkeypatch.setattr(app.main, "ensure_indexes", no_op)
    monkeypatch.setattr(app.main, "_apply_migrations", no_op)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def web_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Skillverse</title>")
    (dist / "assets" / "app.js").write_text("console.log('skillverse')")
    (tmp_path / "secret.txt").write_text("outside the dist dir")
    return dist


@pytest.fixture
def web_client(settings: Settings, web_dist: Path) -> Iterator[TestClient]:
    app = create_app(settings.model_copy(update={"web_dist_dir": web_dist}))
    with TestClient(app) as test_client:
        yield test_client
