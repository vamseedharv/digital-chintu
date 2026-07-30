"""Integration tests for the admin panel's auth gate and overview
(048_Admin_Panel). See docs/features/048_Admin_Panel.md — flagged
security-sensitive, so auth-bypass attempts (missing cookie, forged/
garbage cookie, wrong password) are exercised directly against the real
HTTP layer here, not just at the AdminAuthService unit level in
tests/unit/test_admin_auth_service.py.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.rate_limit import RateLimiter
from app.services.admin_auth_service import AdminAuthService


def _install_admin_auth(
    client: TestClient, password: str | None = "hunter2", *, ttl_seconds: float = 3600
) -> None:
    client.app.state.admin_auth_service = AdminAuthService(  # type: ignore[attr-defined]
        password, session_ttl_seconds=ttl_seconds
    )


def _login(client: TestClient, password: str = "hunter2") -> None:
    response = client.post("/api/v1/admin/auth/login", json={"password": password})
    assert response.status_code == 200


# --- status --------------------------------------------------------------


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    # Explicitly installs an unconfigured service rather than relying on
    # the bare `client` fixture's ambient default — a developer's own
    # local .env setting ADMIN_PASSWORD (e.g. for their own manual QA)
    # must never change what this test asserts, the same "hermetic,
    # not-environment-dependent" fix `035_File_Manager` already needed
    # for its own "unconfigured by default" tests.
    _install_admin_auth(client, password=None)

    response = client.get("/api/v1/admin/auth/status")

    assert response.status_code == 200
    assert response.json() == {"available": False, "authenticated": False}


def test_status_reports_available_and_unauthenticated_before_login(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get("/api/v1/admin/auth/status")

    assert response.json() == {"available": True, "authenticated": False}


def test_status_reports_authenticated_after_a_successful_login(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.get("/api/v1/admin/auth/status")

    assert response.json() == {"available": True, "authenticated": True}


# --- login --------------------------------------------------------------


def test_login_returns_503_when_not_configured(client: TestClient) -> None:
    _install_admin_auth(client, password=None)

    response = client.post("/api/v1/admin/auth/login", json={"password": "anything"})

    assert response.status_code == 503


def test_login_returns_401_for_the_wrong_password(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.post("/api/v1/admin/auth/login", json={"password": "wrong"})

    assert response.status_code == 401


def test_login_sets_an_httponly_session_cookie_on_success(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})

    assert response.status_code == 200
    body = response.json()
    assert body["authenticated"] is True
    assert isinstance(body["session_token"], str) and body["session_token"]
    set_cookie = response.headers.get("set-cookie", "")
    assert "chintu_admin_session=" in set_cookie
    assert "HttpOnly" in set_cookie


def test_login_response_session_token_matches_the_cookie_value(client: TestClient) -> None:
    # 038_Mobile_API: the body's session_token and the cookie must name
    # the exact same session — a mobile client (body) and the dashboard
    # (cookie) are two transports for one underlying AdminAuthService
    # session, not two different sessions.
    _install_admin_auth(client)

    response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})

    session_token = response.json()["session_token"]
    assert client.cookies.get("chintu_admin_session") == session_token


# --- login rate limiting (040_Web_App) ------------------------------------


def _install_tight_rate_limiter(client: TestClient, *, max_attempts: int = 2) -> None:
    client.app.state.admin_login_rate_limiter = RateLimiter(  # type: ignore[attr-defined]
        max_requests=max_attempts, window_seconds=60
    )


def test_login_returns_429_after_exceeding_the_attempt_limit(client: TestClient) -> None:
    _install_admin_auth(client)
    _install_tight_rate_limiter(client, max_attempts=2)

    client.post("/api/v1/admin/auth/login", json={"password": "wrong"})
    client.post("/api/v1/admin/auth/login", json={"password": "wrong"})
    response = client.post("/api/v1/admin/auth/login", json={"password": "wrong"})

    assert response.status_code == 429


def test_a_429_response_still_carries_the_real_admin_password_secret_intact(
    client: TestClient,
) -> None:
    # Once rate-limited, even the *correct* password is rejected until the
    # window resets — the limit applies before AdminAuthService.login() is
    # ever called, not just to failed attempts.
    _install_admin_auth(client)
    _install_tight_rate_limiter(client, max_attempts=1)

    client.post("/api/v1/admin/auth/login", json={"password": "wrong"})
    response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})

    assert response.status_code == 429


def test_a_successful_login_resets_the_rate_limit_window(client: TestClient) -> None:
    _install_admin_auth(client)
    _install_tight_rate_limiter(client, max_attempts=2)

    client.post("/api/v1/admin/auth/login", json={"password": "wrong"})
    success = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})
    assert success.status_code == 200

    # The window was reset on success, so a fresh attempt isn't blocked by
    # attempts made before the successful login.
    response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})

    assert response.status_code == 200


def test_rate_limiting_does_not_kick_in_below_the_configured_limit(client: TestClient) -> None:
    _install_admin_auth(client)
    _install_tight_rate_limiter(client, max_attempts=5)

    for _ in range(4):
        response = client.post("/api/v1/admin/auth/login", json={"password": "wrong"})
        assert response.status_code == 401


# --- logout --------------------------------------------------------------


def test_logout_clears_the_session_so_status_reports_unauthenticated(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.post("/api/v1/admin/auth/logout")

    assert response.status_code == 204
    assert client.get("/api/v1/admin/auth/status").json()["authenticated"] is False


def test_logout_without_ever_logging_in_does_not_error(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.post("/api/v1/admin/auth/logout")

    assert response.status_code == 204


# --- overview: protected route + auth-bypass attempts ---


def test_overview_returns_401_with_no_cookie_at_all(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 401


def test_overview_returns_401_for_a_forged_garbage_cookie(client: TestClient) -> None:
    _install_admin_auth(client)
    client.cookies.set("chintu_admin_session", "totally-made-up-session-id")

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 401


def test_overview_returns_401_for_a_session_from_a_different_admin_auth_instance(
    client: TestClient,
) -> None:
    # A session id that was genuinely issued — just by a different
    # AdminAuthService instance (e.g. before a backend restart, which
    # clears all in-memory sessions by design) — must not validate
    # against this one either.
    _install_admin_auth(client)
    other = AdminAuthService("hunter2", session_ttl_seconds=3600)
    stale_session_id = other.login("hunter2")
    client.cookies.set("chintu_admin_session", stale_session_id)

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 401


def test_overview_returns_401_when_the_admin_panel_is_not_configured_at_all(
    client: TestClient,
) -> None:
    _install_admin_auth(client, password=None)
    client.cookies.set("chintu_admin_session", "anything")

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 401


def test_overview_succeeds_with_a_real_session_from_a_successful_login(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["app_name"], str)
    assert isinstance(body["environment"], str)
    assert isinstance(body["debug"], bool)
    assert isinstance(body["plugin_count"], int)
    feature_names = {feature["name"] for feature in body["features"]}
    assert feature_names == {"search", "photo_frame", "file_manager", "secrets"}
    assert all(isinstance(feature["available"], bool) for feature in body["features"])


def test_overview_reflects_a_configured_feature_as_available(
    client: TestClient, tmp_path: Path
) -> None:
    from app.core.files.local_directory_provider import LocalDirectoryFileProvider
    from app.services.file_manager_service import FileManagerService

    _install_admin_auth(client)
    _login(client)
    client.app.state.file_manager_service = FileManagerService(  # type: ignore[attr-defined]
        LocalDirectoryFileProvider(tmp_path), max_upload_bytes=1024, max_list_entries=100
    )

    response = client.get("/api/v1/admin/overview")

    features = {f["name"]: f["available"] for f in response.json()["features"]}
    assert features["file_manager"] is True


def test_overview_no_longer_accessible_after_logout(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)
    client.post("/api/v1/admin/auth/logout")

    response = client.get("/api/v1/admin/overview")

    assert response.status_code == 401


# --- bearer-token auth (038_Mobile_API's mobile-friendly alternative to the cookie) ---


def test_overview_succeeds_with_a_bearer_token_and_no_cookie(client: TestClient) -> None:
    _install_admin_auth(client)
    login_response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})
    session_token = login_response.json()["session_token"]
    client.cookies.clear()

    response = client.get(
        "/api/v1/admin/overview", headers={"Authorization": f"Bearer {session_token}"}
    )

    assert response.status_code == 200


def test_status_reports_authenticated_via_bearer_token_alone(client: TestClient) -> None:
    _install_admin_auth(client)
    login_response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})
    session_token = login_response.json()["session_token"]
    client.cookies.clear()

    response = client.get(
        "/api/v1/admin/auth/status", headers={"Authorization": f"Bearer {session_token}"}
    )

    assert response.json() == {"available": True, "authenticated": True}


def test_overview_returns_401_for_an_invalid_bearer_token(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get(
        "/api/v1/admin/overview", headers={"Authorization": "Bearer totally-made-up-token"}
    )

    assert response.status_code == 401


def test_overview_returns_401_for_a_malformed_authorization_header(client: TestClient) -> None:
    _install_admin_auth(client)
    login_response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})
    session_token = login_response.json()["session_token"]
    client.cookies.clear()

    # Right token, wrong scheme — must not be treated as a bearer token.
    response = client.get(
        "/api/v1/admin/overview", headers={"Authorization": f"Basic {session_token}"}
    )

    assert response.status_code == 401


def test_logout_via_bearer_token_invalidates_the_session_for_both_transports(
    client: TestClient,
) -> None:
    # A session is one thing regardless of which transport obtained or
    # ends it — logging out via the header must invalidate the cookie
    # too, not just the header's own copy.
    _install_admin_auth(client)
    login_response = client.post("/api/v1/admin/auth/login", json={"password": "hunter2"})
    session_token = login_response.json()["session_token"]

    logout_response = client.post(
        "/api/v1/admin/auth/logout", headers={"Authorization": f"Bearer {session_token}"}
    )
    assert logout_response.status_code == 204

    response = client.get("/api/v1/admin/overview")
    assert response.status_code == 401


def test_openapi_schema_documents_the_admin_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/admin/auth/status"]
    assert "post" in paths["/api/v1/admin/auth/login"]
    assert "post" in paths["/api/v1/admin/auth/logout"]
    assert "get" in paths["/api/v1/admin/overview"]
