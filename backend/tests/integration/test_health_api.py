import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.domain.health import DependencyCheck, HealthReport
from app.main import create_app
from tests.conftest import make_test_client


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"]
    assert body["environment"]


def test_health_reflects_the_configured_app_name(monkeypatch: pytest.MonkeyPatch) -> None:
    # The whole point of app_name being configurable is that this response
    # changes with it — assert against a locally-built client so the env var
    # is set before create_app() (and its cached Settings) run.
    monkeypatch.setenv("APP_NAME", "Jarvis")
    get_settings.cache_clear()

    client = make_test_client(create_app())
    response = client.get("/api/v1/health")

    assert response.json()["app_name"] == "Jarvis"


def test_unknown_route_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404


def test_cors_allows_a_configured_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://allowed.test")
    get_settings.cache_clear()
    client = make_test_client(create_app())

    response = client.get("/api/v1/health", headers={"Origin": "http://allowed.test"})

    assert response.headers["access-control-allow-origin"] == "http://allowed.test"


def test_cors_rejects_an_unconfigured_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://allowed.test")
    get_settings.cache_clear()
    client = make_test_client(create_app())

    response = client.get("/api/v1/health", headers={"Origin": "http://not-allowed.test"})

    # Starlette's CORS middleware still serves the request (CORS is enforced
    # by the browser, not the server) but omits the allow-origin header for
    # an origin that isn't on the allow-list.
    assert "access-control-allow-origin" not in response.headers


def test_openapi_schema_documents_the_health_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health" in response.json()["paths"]


# --- GET /health/detailed (044_Monitoring) ---------------------------------


class _FakeHealthService:
    def __init__(self, report: HealthReport) -> None:
        self._report = report

    def check(self, db: object) -> HealthReport:
        return self._report


def _install_health_service(client: TestClient, report: HealthReport) -> None:
    client.app.state.health_service = _FakeHealthService(report)  # type: ignore[attr-defined]


def test_health_detailed_returns_200_and_ok_when_every_dependency_is_healthy(
    client: TestClient,
) -> None:
    # The real client's own lifespan already starts a real scheduler and a
    # real (isolated, in-memory) database, and the real disk this test
    # machine runs on has plenty of free space — so the default,
    # unmodified health_service already reports everything healthy.
    response = client.get("/api/v1/health/detailed")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    names = {check["name"] for check in body["checks"]}
    assert names == {"database", "scheduler", "disk_space"}
    assert all(check["healthy"] for check in body["checks"])


def test_health_detailed_returns_503_when_a_dependency_is_unhealthy(
    client: TestClient,
) -> None:
    _install_health_service(
        client,
        HealthReport(
            status="degraded",
            checks=[
                DependencyCheck(name="database", healthy=True),
                DependencyCheck(name="scheduler", healthy=False, detail="Scheduler is not running"),
                DependencyCheck(name="disk_space", healthy=True),
            ],
        ),
    )

    response = client.get("/api/v1/health/detailed")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    scheduler_check = next(c for c in body["checks"] if c["name"] == "scheduler")
    assert scheduler_check["healthy"] is False
    assert scheduler_check["detail"] == "Scheduler is not running"


def test_openapi_schema_documents_the_detailed_health_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health/detailed" in response.json()["paths"]
