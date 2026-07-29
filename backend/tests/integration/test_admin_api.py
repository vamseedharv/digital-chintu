"""Integration tests for the admin panel's auth gate and overview
(048_Admin_Panel). See docs/features/048_Admin_Panel.md — flagged
security-sensitive, so auth-bypass attempts (missing cookie, forged/
garbage cookie, wrong password) are exercised directly against the real
HTTP layer here, not just at the AdminAuthService unit level in
tests/unit/test_admin_auth_service.py.
"""

from pathlib import Path

from fastapi.testclient import TestClient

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
    assert response.json() == {"authenticated": True}
    set_cookie = response.headers.get("set-cookie", "")
    assert "chintu_admin_session=" in set_cookie
    assert "HttpOnly" in set_cookie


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


def test_openapi_schema_documents_the_admin_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/admin/auth/status"]
    assert "post" in paths["/api/v1/admin/auth/login"]
    assert "post" in paths["/api/v1/admin/auth/logout"]
    assert "get" in paths["/api/v1/admin/overview"]
