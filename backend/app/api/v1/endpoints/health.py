"""Health check endpoints used by clients, Docker healthchecks, and
monitoring.

`GET /health` (unchanged since Project Setup) is a deliberately cheap
liveness signal — no dependency checks, always `200`, exactly what
`docker-compose.yml`'s own `HEALTHCHECK` already polls every 30s. A
disk-space blip or a momentarily-restarting scheduler must never flip
this to unhealthy and cause Docker to restart a container that's
actually fine.

`GET /health/detailed` (044_Monitoring) is the readiness-style
counterpart: it actually checks the dependencies the feature's own brief
named (database reachable, scheduler alive, disk space), and returns
`503` when any of them is unhealthy — the conventional split between a
liveness probe (is the process alive) and a readiness probe (is it
actually able to serve). Deliberately still public/unauthenticated, the
same posture `/health` already has and for the same reason: an external
monitor or orchestrator needs to reach it without credentials, and
nothing it reports (booleans + short human-readable reasons — see
`app/services/health_service.py`'s own docstring for why no raw
tracebacks) is sensitive.
"""

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import get_settings_service
from app.core.config import get_settings
from app.db.session import get_db
from app.domain.health import STATUS_OK, DependencyCheck
from app.services.health_service import HealthService
from app.services.settings_service import SettingsService

router = APIRouter()


class DependencyCheckResponse(BaseModel):
    name: str
    healthy: bool
    detail: str | None = None


class DetailedHealthResponse(BaseModel):
    status: str
    checks: list[DependencyCheckResponse]


def _to_check_response(check: DependencyCheck) -> DependencyCheckResponse:
    return DependencyCheckResponse(name=check.name, healthy=check.healthy, detail=check.detail)


@router.get("/health")
def get_health(service: SettingsService = Depends(get_settings_service)) -> dict[str, str]:
    settings = get_settings()
    effective = service.get_effective_settings()
    return {
        "status": "ok",
        "app_name": effective.app_name,
        "environment": settings.app_env,
    }


@router.get("/health/detailed", response_model=DetailedHealthResponse)
def get_health_detailed(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> DetailedHealthResponse:
    health_service: HealthService = request.app.state.health_service
    report = health_service.check(db)
    if report.status != STATUS_OK:
        response.status_code = 503
    return DetailedHealthResponse(
        status=report.status,
        checks=[_to_check_response(check) for check in report.checks],
    )
