"""Applies pending database migrations from `backend/migrations/`, once each, in order.

A migration is a file named `NNNN_description.py` that defines `async def migrate(db)`. Every
migration must be idempotent: a run that dies halfway (e.g. a serverless function hitting its
time limit) is retried in full by the next run. Applied migrations are recorded in the
`schema_migrations` collection, and a lease-based lock in `migration_locks` keeps two processes
(e.g. concurrent serverless cold starts) from running them at the same time.
"""

import importlib.util
import logging
import re
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.repositories.migrations import MigrationStateRepository

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
_FILE_PATTERN = re.compile(r"^\d{4}_[a-z0-9_]+\.py$")
# Longer than any single process may run (Vercel functions stop after 300 s), so a lock left by
# a process that was killed expires before anyone would wait on it for long.
DEFAULT_LOCK_LEASE = timedelta(minutes=15)

type MigrateFunction = Callable[[AsyncDatabase[MongoDocument]], Awaitable[None]]


@dataclass(frozen=True)
class Migration:
    name: str
    migrate: MigrateFunction


@dataclass
class MigrationReport:
    applied: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    # True when another process held the lock, so this one applied nothing.
    locked_out: bool = False


class MigrationStateStore(Protocol):
    async def applied_names(self) -> set[str]: ...
    async def mark_applied(self, name: str, *, applied_at: datetime) -> None: ...
    async def try_acquire_lock(self, owner: str, *, now: datetime, lease: timedelta) -> bool: ...
    async def release_lock(self, owner: str) -> None: ...


class MigrationError(Exception):
    """A migration file is malformed or a migration raised."""


def _load(path: Path) -> Migration:
    name = path.stem
    spec = importlib.util.spec_from_file_location(f"skillverse_migrations.m{name}", path)
    if spec is None or spec.loader is None:
        raise MigrationError(f"Cannot load migration {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    migrate = getattr(module, "migrate", None)
    if not callable(migrate):
        raise MigrationError(f"Migration {name} does not define `async def migrate(db)`")
    return Migration(name=name, migrate=migrate)


def discover_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Migrations in `directory`, sorted by their numeric prefix. Missing directory: none."""
    if not directory.is_dir():
        return []
    files = sorted(p for p in directory.iterdir() if _FILE_PATTERN.match(p.name))
    return [_load(path) for path in files]


def _utcnow() -> datetime:
    return datetime.now(UTC)


class MigrationRunner:
    def __init__(
        self,
        store: MigrationStateStore,
        migrations: Sequence[Migration],
        *,
        lock_lease: timedelta = DEFAULT_LOCK_LEASE,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._store = store
        self._migrations = migrations
        self._lock_lease = lock_lease
        self._clock = clock

    async def _pending(self) -> list[Migration]:
        applied = await self._store.applied_names()
        return [m for m in self._migrations if m.name not in applied]

    async def run(self, db: AsyncDatabase[MongoDocument]) -> MigrationReport:
        """Apply every pending migration in order. Raises `MigrationError` if one fails."""
        # Fast path, one query: the usual start-up finds nothing to do and takes no lock.
        if not await self._pending():
            return MigrationReport()

        owner = uuid.uuid4().hex
        if not await self._store.try_acquire_lock(owner, now=self._clock(), lease=self._lock_lease):
            pending = [m.name for m in await self._pending()]
            logger.info("migrations running elsewhere", extra={"pending": pending})
            return MigrationReport(pending=pending, locked_out=True)

        report = MigrationReport()
        try:
            # Re-read under the lock: another process may have finished them meanwhile.
            for migration in await self._pending():
                logger.info("applying migration", extra={"migration": migration.name})
                try:
                    await migration.migrate(db)
                except Exception as exc:
                    raise MigrationError(f"Migration {migration.name} failed: {exc}") from exc
                await self._store.mark_applied(migration.name, applied_at=self._clock())
                report.applied.append(migration.name)
                logger.info("migration applied", extra={"migration": migration.name})
        finally:
            await self._store.release_lock(owner)
        return report


async def apply_pending_migrations(
    db: AsyncDatabase[MongoDocument], directory: Path = MIGRATIONS_DIR
) -> MigrationReport:
    """Apply the pending migrations found in `directory` to `db`."""
    runner = MigrationRunner(MigrationStateRepository(db), discover_migrations(directory))
    return await runner.run(db)
