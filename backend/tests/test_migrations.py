import importlib.util
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar

import pytest
from pymongo.asynchronous.database import AsyncDatabase

import app.main
from app.db.client import MongoDocument
from app.models.catalog import ModelFamily, Tool
from app.services import migrations as migrations_module
from app.services.migrations import (
    DEFAULT_LOCK_LEASE,
    Migration,
    MigrationError,
    MigrationReport,
    MigrationRunner,
    _load,
    apply_pending_migrations,
    discover_migrations,
)
from app.services.tool_folders import folder_pattern

NOW = datetime(2026, 12, 1, tzinfo=UTC)
DB: AsyncDatabase[MongoDocument] = object()  # type: ignore[assignment]  # never touched


class FakeStateStore:
    def __init__(self, applied: set[str] | None = None, *, locked: bool = False) -> None:
        self.applied = dict.fromkeys(applied or set(), NOW)
        self.locked = locked
        self.lock_owner: str | None = None
        self.lock_attempts = 0

    async def applied_names(self) -> set[str]:
        return set(self.applied)

    async def mark_applied(self, name: str, *, applied_at: datetime) -> None:
        self.applied.setdefault(name, applied_at)

    async def try_acquire_lock(self, owner: str, *, now: datetime, lease: timedelta) -> bool:
        self.lock_attempts += 1
        if self.locked:
            return False
        self.locked, self.lock_owner = True, owner
        return True

    async def release_lock(self, owner: str) -> None:
        if self.lock_owner == owner:
            self.locked, self.lock_owner = False, None


def recording(name: str, calls: list[str], *, fail: bool = False) -> Migration:
    async def migrate(_: AsyncDatabase[MongoDocument]) -> None:
        calls.append(name)
        if fail:
            raise RuntimeError("boom")

    return Migration(name=name, migrate=migrate)


def runner(store: FakeStateStore, migrations: list[Migration]) -> MigrationRunner:
    return MigrationRunner(store, migrations, clock=lambda: NOW)


async def test_pending_migrations_run_in_order_and_are_recorded() -> None:
    calls: list[str] = []
    store = FakeStateStore()

    report = await runner(store, [recording("0001_a", calls), recording("0002_b", calls)]).run(DB)

    assert calls == ["0001_a", "0002_b"]
    assert report.applied == ["0001_a", "0002_b"]
    assert set(store.applied) == {"0001_a", "0002_b"}
    assert not store.locked


async def test_applied_migrations_are_skipped() -> None:
    calls: list[str] = []
    store = FakeStateStore({"0001_a"})

    report = await runner(store, [recording("0001_a", calls), recording("0002_b", calls)]).run(DB)

    assert calls == ["0002_b"]
    assert report.applied == ["0002_b"]


async def test_nothing_pending_takes_no_lock() -> None:
    store = FakeStateStore({"0001_a"})

    report = await runner(store, [recording("0001_a", [])]).run(DB)

    assert report == MigrationReport()
    assert store.lock_attempts == 0


async def test_locked_out_process_applies_nothing() -> None:
    calls: list[str] = []
    store = FakeStateStore(locked=True)

    report = await runner(store, [recording("0001_a", calls)]).run(DB)

    assert calls == []
    assert report.locked_out
    assert report.pending == ["0001_a"]


async def test_failed_migration_stops_the_run_and_releases_the_lock() -> None:
    calls: list[str] = []
    store = FakeStateStore()
    migrations = [
        recording("0001_a", calls),
        recording("0002_b", calls, fail=True),
        recording("0003_c", calls),
    ]

    with pytest.raises(MigrationError, match="0002_b"):
        await runner(store, migrations).run(DB)

    assert calls == ["0001_a", "0002_b"]
    assert set(store.applied) == {"0001_a"}
    assert not store.locked


def test_discover_sorts_by_number_and_ignores_other_files(tmp_path: Path) -> None:
    body = "async def migrate(db):\n    return None\n"
    (tmp_path / "0002_second.py").write_text(body)
    (tmp_path / "0001_first.py").write_text(body)
    (tmp_path / "helpers.py").write_text("raise RuntimeError('must not be imported')\n")
    (tmp_path / "README.md").write_text("notes")

    assert [m.name for m in discover_migrations(tmp_path)] == ["0001_first", "0002_second"]


def test_discover_without_directory_finds_nothing(tmp_path: Path) -> None:
    assert discover_migrations(tmp_path / "missing") == []


def test_discover_rejects_a_file_without_migrate(tmp_path: Path) -> None:
    (tmp_path / "0001_broken.py").write_text("VALUE = 1\n")

    with pytest.raises(MigrationError, match="0001_broken"):
        discover_migrations(tmp_path)


def test_repository_migrations_are_discoverable() -> None:
    names = [m.name for m in discover_migrations()]

    assert "0001_group_identical_items" in names
    assert "0007_copy_repository_stars_to_items" in names
    assert "0009_add_user_roles" in names


async def test_startup_keeps_serving_when_a_migration_fails(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def failing(_: AsyncDatabase[MongoDocument]) -> MigrationReport:
        raise MigrationError("Migration 0001_a failed: boom")

    # Undo conftest's no-op to exercise the real start-up hook.
    monkeypatch.undo()
    monkeypatch.setattr(app.main, "apply_pending_migrations", failing)

    await app.main._apply_migrations(DB)

    assert "migrations failed" in caplog.text


def _load_migration(name: str) -> Any:
    from app.services.migrations import MIGRATIONS_DIR, discover_migrations

    assert name in [m.name for m in discover_migrations(MIGRATIONS_DIR)]
    spec = importlib.util.spec_from_file_location(f"m_{name}", MIGRATIONS_DIR / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tool_for(folders: dict[str, tuple[Tool, ModelFamily]], file_path: str) -> Tool | None:
    for folder, (tool, _) in folders.items():
        if re.search(folder_pattern(folder), file_path):
            return tool
    return None


def test_tool_folder_migration_matches_only_tool_folders() -> None:
    folders = _load_migration("0002_mark_tool_folder_items").TOOL_FOLDERS

    assert _tool_for(folders, ".github/agents/planner.agent.md") is Tool.GITHUB_COPILOT
    assert _tool_for(folders, "plugins/x/.github/skills/a/SKILL.md") is Tool.GITHUB_COPILOT
    assert _tool_for(folders, ".cursor/skills/a11y-audit/SKILL.md") is Tool.CURSOR
    assert _tool_for(folders, ".claude/agents/github.md") is None
    assert _tool_for(folders, "my.cursor/agents/a.md") is None


def test_opencode_and_qoder_migration_marks_their_folders() -> None:
    folders = _load_migration("0003_mark_opencode_and_qoder_items").TOOL_FOLDERS

    assert _tool_for(folders, ".opencode/agent/review.md") is Tool.OPENCODE
    assert _tool_for(folders, ".qoder/agents/reviewer.md") is Tool.QODER
    assert _tool_for(folders, ".qoder/skills/pdf/SKILL.md") is Tool.QODER
    assert _tool_for(folders, "xqoder/agents/a.md") is None
    assert _tool_for(folders, ".cursor/skills/a/SKILL.md") is None


def test_antigravity_migration_marks_its_folders() -> None:
    folders = _load_migration("0006_mark_antigravity_items").TOOL_FOLDERS

    assert _tool_for(folders, "antigravity/agents/change-expectation-agent.md") is Tool.ANTIGRAVITY
    assert _tool_for(folders, "x/.antigravity/skills/a/SKILL.md") is Tool.ANTIGRAVITY
    assert _tool_for(folders, ".agent/skills/pdf/SKILL.md") is Tool.ANTIGRAVITY
    assert _tool_for(folders, ".agents/skills/pdf/SKILL.md") is None
    assert _tool_for(folders, "my-antigravity/agents/a.md") is None


class RecordingStore(FakeStateStore):
    def __init__(self) -> None:
        super().__init__()
        self.acquired: list[tuple[str, datetime, timedelta]] = []
        self.released: list[str] = []

    async def try_acquire_lock(self, owner: str, *, now: datetime, lease: timedelta) -> bool:
        self.acquired.append((owner, now, lease))
        return await super().try_acquire_lock(owner, now=now, lease=lease)

    async def release_lock(self, owner: str) -> None:
        self.released.append(owner)
        await super().release_lock(owner)


async def test_run_passes_the_lock_details_the_database_and_the_time() -> None:
    seen: list[object] = []
    store = RecordingStore()

    async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
        seen.append(db)

    lease = timedelta(minutes=3)
    await MigrationRunner(
        store, [Migration("0001_a", migrate)], lock_lease=lease, clock=lambda: NOW
    ).run(DB)

    [(owner, now, used_lease)] = store.acquired
    assert len(owner) == 32
    assert (now, used_lease) == (NOW, lease)
    assert store.released == [owner]
    assert seen == [DB]
    assert store.applied["0001_a"] == NOW


async def test_run_holds_the_lock_for_the_default_lease() -> None:
    store = RecordingStore()

    await MigrationRunner(store, [recording("0001_a", [])]).run(DB)

    [(_, now, lease)] = store.acquired
    assert lease == DEFAULT_LOCK_LEASE
    assert now.tzinfo is UTC


def test_loading_a_file_python_cannot_import_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "0001_a.txt"
    path.write_text("")

    with pytest.raises(MigrationError) as error:
        _load(path)

    assert str(error.value) == "Cannot load migration 0001_a"


def test_a_migration_without_migrate_is_refused_by_name(tmp_path: Path) -> None:
    (tmp_path / "0001_a.py").write_text("x = 1\n")

    with pytest.raises(MigrationError) as error:
        discover_migrations(tmp_path)

    assert str(error.value) == "Migration 0001_a does not define `async def migrate(db)`"


class FakeMigrationStateRepository(FakeStateStore):
    created_with: object = None

    def __init__(self, db: object) -> None:
        super().__init__()
        FakeMigrationStateRepository.created_with = db


async def test_apply_pending_migrations_runs_the_files_of_a_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "0001_mark.py").write_text("async def migrate(db):\n    db.marks.append('0001')\n")
    monkeypatch.setattr(migrations_module, "MigrationStateRepository", FakeMigrationStateRepository)

    class Database:
        marks: ClassVar[list[str]] = []

    db: Any = Database()
    report = await apply_pending_migrations(db, tmp_path)

    assert report.applied == ["0001_mark"]
    assert Database.marks == ["0001"]
    assert FakeMigrationStateRepository.created_with is db


def test_migration_clock_is_utc() -> None:
    assert migrations_module._utcnow().tzinfo is UTC
