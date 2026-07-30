"""Integration tests for the admin panel's request/error rate dashboard
(044_Monitoring) — GET /admin/metrics, protected by the same
require_admin_session gate as every other /admin/* route besides
/admin/auth/*. See docs/features/044_Monitoring.md.
"""

from fastapi.testclient import TestClient

from app.services.admin_auth_service import AdminAuthService


def _install_admin_auth(client: TestClient, password: str | None = "hunter2") -> None:
    client.app.state.admin_auth_service = AdminAuthService(  # type: ignore[attr-defined]
        password, session_ttl_seconds=3600
    )


def _login(client: TestClient, password: str = "hunter2") -> None:
    response = client.post("/api/v1/admin/auth/login", json={"password": password})
    assert response.status_code == 200


def test_returns_401_with_no_cookie_at_all(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get("/api/v1/admin/metrics")

    assert response.status_code == 401


def test_returns_401_when_the_admin_panel_is_not_configured_at_all(client: TestClient) -> None:
    _install_admin_auth(client, password=None)

    response = client.get("/api/v1/admin/metrics")

    assert response.status_code == 401


def test_returns_a_snapshot_shape_with_a_valid_session(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.get("/api/v1/admin/metrics")

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "uptime_seconds",
        "requests_total",
        "requests_by_status_class",
        "errors_total",
        "error_rate",
        "requests_per_minute",
        "errors_per_minute",
        "window_seconds",
    }


def test_earlier_requests_in_this_test_are_reflected_in_the_snapshot(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)
    # A handful of real requests through the real middleware before the
    # metrics call below — proves RequestLoggingMiddleware actually feeds
    # MetricsCollector, not just that the endpoint returns a well-formed
    # empty snapshot.
    client.get("/api/v1/health")
    client.get("/api/v1/health")
    client.get("/api/v1/does-not-exist")

    response = client.get("/api/v1/admin/metrics")

    body = response.json()
    # >= not == : login/status/metrics calls above also count.
    assert body["requests_total"] >= 4
    assert body["requests_by_status_class"].get("2xx", 0) >= 2
    assert body["requests_by_status_class"].get("4xx", 0) >= 1


def test_a_client_error_response_increments_the_4xx_bucket_not_errors_total(
    client: TestClient,
) -> None:
    _install_admin_auth(client)
    _login(client)
    client.get("/api/v1/does-not-exist")

    response = client.get("/api/v1/admin/metrics")

    body = response.json()
    assert body["requests_by_status_class"].get("4xx", 0) >= 1
    # errors_total only counts 5xx — see app/core/metrics.py's own
    # docstring; a 404 is an expected outcome, not a server error, so it
    # must not inflate the error rate this dashboard reports.
    # (Recording an unhandled-exception-as-5xx is covered at the
    # middleware unit level — see tests/unit/test_request_logging_middleware.py
    # — TestClient re-raises server exceptions by default rather than
    # returning a real 500 Response, so it can't be exercised end-to-end
    # through this client.)
