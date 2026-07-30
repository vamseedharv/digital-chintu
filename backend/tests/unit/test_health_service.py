"""Unit tests for HealthService (044_Monitoring) — each dependency check
exercised independently, with the other two forced healthy so a test's
own assertion is about exactly one check's contribution to overall
`status`.
"""

import shutil
from collections import namedtuple
from pathlib import Path
from typing import cast

import pytest
from apscheduler.schedulers.base import BaseScheduler
from sqlalchemy.orm import Session

from app.domain.health import STATUS_DEGRADED, STATUS_OK
from app.services.health_service import HealthService

_DiskUsage = namedtuple("_DiskUsage", ["total", "used", "free"])


class _FakeScheduler:
    def __init__(self, *, running: bool) -> None:
        self.running = running


class _BrokenSession:
    """A minimal stand-in whose `execute()` always raises — real
    SQLAlchemy Session failures (a dropped connection, a locked file) are
    awkward to induce deterministically against a real in-memory
    database (a plain `SELECT 1` needs no table and survives most of the
    ways a test could try to break a real session), so this fakes the
    one thing `HealthService._check_database` actually calls."""

    def execute(self, *args: object, **kwargs: object) -> None:
        raise RuntimeError("simulated database failure")


def _make_service(
    tmp_path: Path,
    *,
    scheduler_running: bool = True,
    min_disk_free_percent: float = 0.0,
) -> HealthService:
    return HealthService(
        scheduler=cast(BaseScheduler, _FakeScheduler(running=scheduler_running)),
        disk_path=tmp_path,
        min_disk_free_percent=min_disk_free_percent,
    )


class TestDatabaseCheck:
    def test_reports_healthy_when_the_query_succeeds(
        self, tmp_path: Path, db_session: Session
    ) -> None:
        service = _make_service(tmp_path)

        report = service.check(db_session)

        db_check = next(c for c in report.checks if c.name == "database")
        assert db_check.healthy is True
        assert db_check.detail is None

    def test_reports_unhealthy_and_degrades_overall_status_when_the_query_fails(
        self, tmp_path: Path
    ) -> None:
        service = _make_service(tmp_path)

        report = service.check(cast(Session, _BrokenSession()))

        db_check = next(c for c in report.checks if c.name == "database")
        assert db_check.healthy is False
        assert db_check.detail is not None
        assert report.status == STATUS_DEGRADED

    def test_detail_never_leaks_a_raw_exception_message(self, tmp_path: Path) -> None:
        service = _make_service(tmp_path)

        report = service.check(cast(Session, _BrokenSession()))

        db_check = next(c for c in report.checks if c.name == "database")
        assert "simulated database failure" not in (db_check.detail or "")


class TestSchedulerCheck:
    def test_reports_healthy_when_running(self, tmp_path: Path, db_session: Session) -> None:
        service = _make_service(tmp_path, scheduler_running=True)

        report = service.check(db_session)

        check = next(c for c in report.checks if c.name == "scheduler")
        assert check.healthy is True
        assert check.detail is None

    def test_reports_unhealthy_and_degrades_overall_status_when_not_running(
        self, tmp_path: Path, db_session: Session
    ) -> None:
        service = _make_service(tmp_path, scheduler_running=False)

        report = service.check(db_session)

        check = next(c for c in report.checks if c.name == "scheduler")
        assert check.healthy is False
        assert check.detail is not None
        assert report.status == STATUS_DEGRADED


class TestDiskSpaceCheck:
    def test_reports_healthy_when_free_space_is_above_the_threshold(
        self, tmp_path: Path, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            shutil, "disk_usage", lambda path: _DiskUsage(total=1000, used=100, free=900)
        )
        service = _make_service(tmp_path, min_disk_free_percent=10.0)

        report = service.check(db_session)

        check = next(c for c in report.checks if c.name == "disk_space")
        assert check.healthy is True
        assert check.detail is None
        assert report.status == STATUS_OK

    def test_reports_unhealthy_and_degrades_overall_status_when_below_the_threshold(
        self, tmp_path: Path, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            shutil, "disk_usage", lambda path: _DiskUsage(total=1000, used=950, free=50)
        )
        service = _make_service(tmp_path, min_disk_free_percent=10.0)

        report = service.check(db_session)

        check = next(c for c in report.checks if c.name == "disk_space")
        assert check.healthy is False
        assert check.detail is not None
        assert "5.0%" in check.detail
        assert report.status == STATUS_DEGRADED

    def test_reports_unhealthy_without_raising_when_the_path_is_unreadable(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _raise(path: Path) -> _DiskUsage:
            raise OSError("no such path")

        monkeypatch.setattr(shutil, "disk_usage", _raise)
        service = _make_service(Path("does-not-exist"))

        report = service.check(db_session)

        check = next(c for c in report.checks if c.name == "disk_space")
        assert check.healthy is False
        assert report.status == STATUS_DEGRADED


class TestOverallStatus:
    def test_status_is_ok_when_every_check_is_healthy(
        self, tmp_path: Path, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            shutil, "disk_usage", lambda path: _DiskUsage(total=1000, used=100, free=900)
        )
        service = _make_service(tmp_path, scheduler_running=True, min_disk_free_percent=10.0)

        report = service.check(db_session)

        assert report.status == STATUS_OK
        assert len(report.checks) == 3
