"""Integration tests for household user login/logout/status
(037_User_Profiles) — GET /api/v1/auth/status, POST /api/v1/auth/login,
POST /api/v1/auth/logout. See tests/integration/test_users_api.py for
profile CRUD; this file is auth/session behavior only.
"""

from fastapi.testclient import TestClient


def _create_user(client: TestClient, username: str = "alice", password: str = "hunter22") -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "username": username,
            "password": password,
            "display_name": "Alice",
            "avatar_color": "#ff0000",
        },
    )
    assert response.status_code == 201


# --- status ----------------------------------------------------------------


def test_status_reports_unavailable_when_no_profile_exists_yet(client: TestClient) -> None:
    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json() == {"available": False, "authenticated": False, "user": None}


def test_status_reports_available_and_unauthenticated_once_a_profile_exists(
    client: TestClient,
) -> None:
    _create_user(client)

    response = client.get("/api/v1/auth/status")

    body = response.json()
    assert body["available"] is True
    assert body["authenticated"] is False
    assert body["user"] is None


def test_status_reports_authenticated_after_a_successful_login(client: TestClient) -> None:
    _create_user(client)
    client.post("/api/v1/auth/login", json={"username": "alice", "password": "hunter22"})

    response = client.get("/api/v1/auth/status")

    body = response.json()
    assert body["authenticated"] is True
    assert body["user"]["username"] == "alice"


def test_status_does_not_error_for_a_forged_garbage_cookie(client: TestClient) -> None:
    client.cookies.set("chintu_user_session", "totally-made-up-session-id")

    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json()["authenticated"] is False


# --- login -------------------------------------------------------------


def test_login_returns_401_for_an_unknown_username(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": "nobody", "password": "anything"}
    )

    assert response.status_code == 401


def test_login_returns_401_for_the_wrong_password(client: TestClient) -> None:
    _create_user(client)

    response = client.post("/api/v1/auth/login", json={"username": "alice", "password": "wrong"})

    assert response.status_code == 401


def test_login_sets_an_httponly_session_cookie_on_success(client: TestClient) -> None:
    _create_user(client)

    response = client.post("/api/v1/auth/login", json={"username": "alice", "password": "hunter22"})

    assert response.status_code == 200
    body = response.json()
    assert body["authenticated"] is True
    assert isinstance(body["session_token"], str) and body["session_token"]
    assert body["user"]["username"] == "alice"
    set_cookie = response.headers.get("set-cookie", "")
    assert "chintu_user_session=" in set_cookie
    assert "HttpOnly" in set_cookie


def test_login_response_session_token_matches_the_cookie_value(client: TestClient) -> None:
    _create_user(client)

    response = client.post("/api/v1/auth/login", json={"username": "alice", "password": "hunter22"})

    session_token = response.json()["session_token"]
    assert client.cookies.get("chintu_user_session") == session_token


# --- logout ------------------------------------------------------------


def test_logout_clears_the_session_so_status_reports_unauthenticated(client: TestClient) -> None:
    _create_user(client)
    client.post("/api/v1/auth/login", json={"username": "alice", "password": "hunter22"})

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert client.get("/api/v1/auth/status").json()["authenticated"] is False


def test_logout_without_ever_logging_in_does_not_error(client: TestClient) -> None:
    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 204


# --- bearer-token auth (mirrors 038_Mobile_API's admin support) -----------


def test_status_reports_authenticated_via_bearer_token_alone(client: TestClient) -> None:
    _create_user(client)
    login_response = client.post(
        "/api/v1/auth/login", json={"username": "alice", "password": "hunter22"}
    )
    session_token = login_response.json()["session_token"]
    client.cookies.clear()

    response = client.get(
        "/api/v1/auth/status", headers={"Authorization": f"Bearer {session_token}"}
    )

    assert response.json()["authenticated"] is True


def test_openapi_schema_documents_the_auth_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/auth/status"]
    assert "post" in paths["/api/v1/auth/login"]
    assert "post" in paths["/api/v1/auth/logout"]
