import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from apscheduler.schedulers.base import BaseScheduler
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services.backup_service import BackupService
from app.services.health_service import HealthService


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    """Settings are cached process-wide via @lru_cache; without this, an env
    var set by one test can leak into the next test's Settings() instance."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _isolate_logging(monkeypatch: pytest.MonkeyPatch) -> None:
    """`configure_logging()` (app/core/logging.py) runs on every
    `create_app()` call and writes to `settings.log_dir` — without this,
    the full test suite would append to the developer's real
    `backend/logs/backend.log` on every run, the same "touches the real
    developer instance" gap `036_Backup_Restore`'s own test-isolation fix
    already caught and fixed for `BackupService`. Unlike that fix, no
    special-case override in `make_test_client()` is needed here:
    `LogService` (043_Logging) resolves its file path from
    `settings.log_dir` too, so pointing `LOG_DIR` at a tmp dir isolates
    both at once.

    Deliberately its own `tempfile.mkdtemp()`, not pytest's own shared
    per-test `tmp_path` fixture: several existing tests (e.g.
    tests/integration/test_files_api.py) use `tmp_path` directly as their
    `FILE_MANAGER_ROOT` and assert its exact directory listing — sharing
    `tmp_path` here would silently create a `logs/` entry inside that
    listing and break those assertions. A real collision this feature
    introduced and caught via `make test`, not a hypothetical."""
    log_dir = Path(tempfile.mkdtemp(prefix="chintu-test-logs-"))
    monkeypatch.setenv("LOG_DIR", str(log_dir))


class _AlwaysRunningScheduler:
    """`create_app()`'s real `health_service` (044_Monitoring) checks the
    real, global APScheduler instance's `.running` flag — but this test
    harness never enters the FastAPI app as an ASGI lifespan context
    manager (a bare `TestClient(app)`, not `with TestClient(app) as c:`),
    so `scheduler.start()` never actually runs and `.running` is `False`
    for the *entire* test suite, in every test file, regardless of this
    feature. A real, pre-existing gap this feature's own health check was
    simply the first thing to ever assert against and expose. Overriding
    the scheduler here — the same class of fix `BackupService`'s own
    override above already needed for a different construction-time
    dependency that doesn't naturally go through DI overrides."""

    running = True


def make_test_client(app: FastAPI) -> TestClient:
    """Build a TestClient backed by an isolated, in-memory settings
    database, instead of the real DATABASE_URL file. Use this — never a
    bare TestClient(create_app()) — anywhere a test needs to construct its
    own app (e.g. after monkeypatching env vars), so tests can never read or
    write the developer's real backend/data/chintu.db.

    StaticPool keeps a single in-memory connection alive for the engine's
    lifetime — the default pool would hand out a fresh (and separately
    empty) in-memory database per checkout.

    `app.state.backup_service` (036_Backup_Restore) is also replaced here.
    Unlike ordinary DB access, `BackupService` never goes through the
    `get_db` dependency at all — it opens `settings.database_url` directly
    via raw `sqlite3` connections, so overriding `get_db` alone does
    *not* stop it from reading/writing the developer's real
    backend/data/chintu.db and real FILE_MANAGER_ROOT. Without this, a
    test that exercises `/admin/backup` or `/admin/backup/restore` would
    silently violate this function's own "never touch the real database"
    guarantee.

    `app.state.health_service` (044_Monitoring) is replaced for two
    reasons: `_AlwaysRunningScheduler` above (the scheduler check would
    otherwise always report unhealthy, in every test, not because of any
    real bug), and because its disk-space check otherwise reports this
    *developer's actual machine's* real free disk percentage — genuinely
    below the default 10% threshold on the machine this was built on,
    which would make `/health/detailed` flip unhealthy based on host
    environment rather than the feature's own correctness. Both are real
    gaps found by running the actual integration tests, not hypothetical.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db() -> Iterator[Session]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    tmp_dir = Path(tempfile.mkdtemp(prefix="chintu-test-backup-"))
    app.state.backup_service = BackupService(
        database_url=f"sqlite:///{(tmp_dir / 'test.db').as_posix()}",
        file_manager_root=tmp_dir / "files",
        dispose_engine=lambda: None,
    )

    app.state.health_service = HealthService(
        scheduler=cast(BaseScheduler, _AlwaysRunningScheduler()),
        disk_path=tmp_dir,
        min_disk_free_percent=0.0,
    )

    return TestClient(app)


@pytest.fixture()
def client() -> TestClient:
    return make_test_client(create_app())


@pytest.fixture()
def db_session() -> Iterator[Session]:
    """A plain, isolated in-memory Session for tests that exercise a
    repository or service directly, without going through FastAPI at all."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
