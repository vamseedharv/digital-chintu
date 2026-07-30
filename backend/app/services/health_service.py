"""Business logic for extended health checks (044_Monitoring): database
reachability, scheduler liveness, and disk free space — the three
dependency checks the feature's own brief named explicitly. See
docs/features/044_Monitoring.md.

Every check below is defensive by design: a dependency being broken must
never turn into a 500 from the health endpoint itself (that would defeat
the entire point of a health check), so each one catches broadly and
reports `healthy=False` with a short, human-readable `detail` instead of
letting an exception propagate. `detail` is deliberately a short message,
never a raw traceback — this is public, unauthenticated data (the same
posture `GET /api/v1/health` already has), so it must not leak internal
paths, connection strings, or stack traces the way an admin-only surface
like `048_Admin_Panel`'s log viewer safely could.
"""

import shutil
from pathlib import Path

from apscheduler.schedulers.base import BaseScheduler
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.health import STATUS_DEGRADED, STATUS_OK, DependencyCheck, HealthReport


class HealthService:
    def __init__(
        self,
        scheduler: BaseScheduler,
        disk_path: Path,
        min_disk_free_percent: float,
    ) -> None:
        self._scheduler = scheduler
        self._disk_path = disk_path
        self._min_disk_free_percent = min_disk_free_percent

    def check(self, db: Session) -> HealthReport:
        checks = [
            self._check_database(db),
            self._check_scheduler(),
            self._check_disk_space(),
        ]
        status = STATUS_OK if all(c.healthy for c in checks) else STATUS_DEGRADED
        return HealthReport(status=status, checks=checks)

    def _check_database(self, db: Session) -> DependencyCheck:
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            return DependencyCheck(name="database", healthy=False, detail="Database unreachable")
        return DependencyCheck(name="database", healthy=True)

    def _check_scheduler(self) -> DependencyCheck:
        healthy = self._scheduler.running
        return DependencyCheck(
            name="scheduler",
            healthy=healthy,
            detail=None if healthy else "Scheduler is not running",
        )

    def _check_disk_space(self) -> DependencyCheck:
        try:
            usage = shutil.disk_usage(self._disk_path)
        except OSError:
            return DependencyCheck(
                name="disk_space", healthy=False, detail="Could not read disk usage"
            )
        free_percent = (usage.free / usage.total * 100) if usage.total else 0.0
        healthy = free_percent >= self._min_disk_free_percent
        return DependencyCheck(
            name="disk_space",
            healthy=healthy,
            detail=None if healthy else f"Only {free_percent:.1f}% free",
        )
