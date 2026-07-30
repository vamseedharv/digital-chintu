"""Integration tests for household user profile CRUD and per-profile
settings overrides (037_User_Profiles) — GET/POST /api/v1/users,
GET/PATCH/DELETE /api/v1/users/me, PUT /api/v1/users/me/settings, and
GET /api/v1/settings's optional per-user overlay. See
tests/integration/test_auth_api.py for login/logout/status.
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


def _login(client: TestClient, username: str = "alice", password: str = "hunter22") -> None:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200


# --- GET /users (public) --------------------------------------------------


def test_list_users_is_empty_before_any_profile_exists(client: TestClient) -> None:
    response = client.get("/api/v1/users")

    assert response.status_code == 200
    assert response.json() == {"users": []}


def test_list_users_never_includes_a_password_hash(client: TestClient) -> None:
    _create_user(client)

    response = client.get("/api/v1/users")

    body = response.json()
    assert "password" not in body["users"][0]
    assert "password_hash" not in body["users"][0]


# --- POST /users (bootstrap vs. authenticated) ------------------------


def test_creating_the_first_profile_requires_no_session(client: TestClient) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "username": "alice",
            "password": "hunter22",
            "display_name": "Alice",
            "avatar_color": "#ff0000",
        },
    )

    assert response.status_code == 201
    assert response.json()["username"] == "alice"


def test_creating_a_second_profile_without_a_session_returns_401(client: TestClient) -> None:
    _create_user(client, "alice")

    response = client.post(
        "/api/v1/users",
        json={
            "username": "bob",
            "password": "hunter22",
            "display_name": "Bob",
            "avatar_color": "#00ff00",
        },
    )

    assert response.status_code == 401


def test_creating_a_second_profile_with_a_valid_session_succeeds(client: TestClient) -> None:
    _create_user(client, "alice")
    _login(client, "alice")

    response = client.post(
        "/api/v1/users",
        json={
            "username": "bob",
            "password": "hunter22",
            "display_name": "Bob",
            "avatar_color": "#00ff00",
        },
    )

    assert response.status_code == 201
    assert response.json()["username"] == "bob"


def test_a_duplicate_username_returns_409(client: TestClient) -> None:
    _create_user(client, "alice")
    _login(client, "alice")

    response = client.post(
        "/api/v1/users",
        json={
            "username": "alice",
            "password": "hunter22",
            "display_name": "Alice Again",
            "avatar_color": "#0000ff",
        },
    )

    assert response.status_code == 409


def test_an_invalid_username_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "username": "ab",
            "password": "hunter22",
            "display_name": "Alice",
            "avatar_color": "#ff0000",
        },
    )

    assert response.status_code == 422


def test_a_too_short_password_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "username": "alice",
            "password": "short",
            "display_name": "Alice",
            "avatar_color": "#ff0000",
        },
    )

    assert response.status_code == 422


# --- GET/PATCH/DELETE /users/me ----------------------------------------


def test_get_current_user_returns_401_without_a_session(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")

    assert response.status_code == 401


def test_get_current_user_returns_the_logged_in_profile(client: TestClient) -> None:
    _create_user(client)
    _login(client)

    response = client.get("/api/v1/users/me")

    assert response.status_code == 200
    assert response.json()["username"] == "alice"


def test_update_current_user_changes_the_display_name(client: TestClient) -> None:
    _create_user(client)
    _login(client)

    response = client.patch("/api/v1/users/me", json={"display_name": "Ali"})

    assert response.status_code == 200
    assert response.json()["display_name"] == "Ali"


def test_update_current_user_returns_401_without_a_session(client: TestClient) -> None:
    response = client.patch("/api/v1/users/me", json={"display_name": "Ali"})

    assert response.status_code == 401


def test_delete_current_user_removes_the_profile(client: TestClient) -> None:
    _create_user(client)
    _login(client)

    response = client.delete("/api/v1/users/me")

    assert response.status_code == 204
    assert client.get("/api/v1/users").json() == {"users": []}


def test_delete_current_user_invalidates_the_session(client: TestClient) -> None:
    _create_user(client)
    _login(client)
    client.delete("/api/v1/users/me")

    response = client.get("/api/v1/auth/status")

    assert response.json()["authenticated"] is False


def test_delete_current_user_returns_401_without_a_session(client: TestClient) -> None:
    response = client.delete("/api/v1/users/me")

    assert response.status_code == 401


# --- PUT /users/me/settings + GET /api/v1/settings overlay -----------


def test_update_current_user_settings_returns_401_without_a_session(client: TestClient) -> None:
    response = client.put("/api/v1/users/me/settings", json={"theme": "dark"})

    assert response.status_code == 401


def test_get_current_user_settings_returns_401_without_a_session(client: TestClient) -> None:
    response = client.get("/api/v1/users/me/settings")

    assert response.status_code == 401


def test_get_current_user_settings_reports_no_overrides_by_default(client: TestClient) -> None:
    _create_user(client)
    _login(client)

    response = client.get("/api/v1/users/me/settings")

    assert response.status_code == 200
    assert response.json() == {"theme": None, "tts_voice": None, "default_language": None}


def test_get_current_user_settings_reports_a_raw_override_distinct_from_the_household_default(
    client: TestClient,
) -> None:
    _create_user(client)
    _login(client)
    client.put("/api/v1/users/me/settings", json={"theme": "dark"})

    response = client.get("/api/v1/users/me/settings")

    assert response.json() == {"theme": "dark", "tts_voice": None, "default_language": None}


def test_get_current_user_settings_reports_none_again_after_clearing(client: TestClient) -> None:
    _create_user(client)
    _login(client)
    client.put("/api/v1/users/me/settings", json={"theme": "dark"})
    client.put("/api/v1/users/me/settings", json={"theme": None})

    response = client.get("/api/v1/users/me/settings")

    assert response.json()["theme"] is None


def test_setting_a_theme_override_is_reflected_in_get_settings_while_logged_in(
    client: TestClient,
) -> None:
    _create_user(client)
    _login(client)
    household_default = client.get("/api/v1/settings").json()["default_theme"]
    override_theme = "dark" if household_default != "dark" else "light"

    put_response = client.put("/api/v1/users/me/settings", json={"theme": override_theme})
    assert put_response.status_code == 204

    response = client.get("/api/v1/settings")
    assert response.json()["default_theme"] == override_theme


def test_an_unauthenticated_caller_never_sees_another_users_override(
    client: TestClient,
) -> None:
    _create_user(client)
    _login(client)
    household_default = client.get("/api/v1/settings").json()["default_theme"]
    override_theme = "dark" if household_default != "dark" else "light"
    client.put("/api/v1/users/me/settings", json={"theme": override_theme})
    client.cookies.clear()

    response = client.get("/api/v1/settings")

    assert response.json()["default_theme"] == household_default


def test_clearing_a_theme_override_reverts_to_the_household_default(client: TestClient) -> None:
    _create_user(client)
    _login(client)
    household_default = client.get("/api/v1/settings").json()["default_theme"]
    override_theme = "dark" if household_default != "dark" else "light"
    client.put("/api/v1/users/me/settings", json={"theme": override_theme})

    clear_response = client.put("/api/v1/users/me/settings", json={"theme": None})
    assert clear_response.status_code == 204

    response = client.get("/api/v1/settings")
    assert response.json()["default_theme"] == household_default


def test_setting_a_tts_voice_override_is_reflected_in_get_settings(client: TestClient) -> None:
    _create_user(client)
    _login(client)

    put_response = client.put("/api/v1/users/me/settings", json={"tts_voice": "en_US-amy-medium"})
    assert put_response.status_code == 204

    response = client.get("/api/v1/settings")
    assert response.json()["tts_voice"] == "en_US-amy-medium"


def test_setting_a_default_language_override_is_reflected_in_get_settings(
    client: TestClient,
) -> None:
    _create_user(client)
    _login(client)

    put_response = client.put("/api/v1/users/me/settings", json={"default_language": "es-ES"})
    assert put_response.status_code == 204

    response = client.get("/api/v1/settings")
    assert response.json()["default_language"] == "es-ES"


def test_patch_settings_writes_the_household_default_not_a_personal_override(
    client: TestClient,
) -> None:
    _create_user(client)
    _login(client)
    client.put("/api/v1/users/me/settings", json={"theme": "dark"})

    # PATCH /settings still changes the household-wide default directly,
    # unaffected by the per-user override above.
    patch_response = client.patch("/api/v1/settings", json={"default_theme": "light"})
    assert patch_response.status_code == 200

    # The logged-in user's own override still wins over whatever PATCH
    # just set household-wide.
    still_overlaid = client.get("/api/v1/settings")
    assert still_overlaid.json()["default_theme"] == "dark"

    # An unauthenticated caller sees the new household default PATCH set,
    # confirming the household-wide write itself really did change.
    client.cookies.clear()
    unauthenticated_response = client.get("/api/v1/settings")
    assert unauthenticated_response.json()["default_theme"] == "light"


def test_openapi_schema_documents_the_users_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/users"]
    assert "post" in paths["/api/v1/users"]
    assert "get" in paths["/api/v1/users/me"]
    assert "patch" in paths["/api/v1/users/me"]
    assert "delete" in paths["/api/v1/users/me"]
    assert "put" in paths["/api/v1/users/me/settings"]
