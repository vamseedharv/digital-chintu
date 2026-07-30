"""Domain-level concepts for extended health checks (044_Monitoring) —
framework-independent, no SQLAlchemy/APScheduler/filesystem coupling.
See docs/features/044_Monitoring.md.
"""

from dataclasses import dataclass

STATUS_OK = "ok"
STATUS_DEGRADED = "degraded"


@dataclass(frozen=True)
class DependencyCheck:
    """One dependency's result — `detail` is `None` exactly when `healthy`
    is `True`; a human-readable reason otherwise (never a raw stack trace,
    since this is public, unauthenticated data — see
    `app/services/health_service.py`'s own docstring)."""

    name: str
    healthy: bool
    detail: str | None = None


@dataclass(frozen=True)
class HealthReport:
    """`status` is `STATUS_OK` only when every check is healthy, otherwise
    `STATUS_DEGRADED` — there's no partial/three-state status here (unlike
    e.g. a Kubernetes-style ready/not-ready-but-starting distinction),
    since this app has no startup-probe-vs-readiness-probe split to model."""

    status: str
    checks: list[DependencyCheck]
