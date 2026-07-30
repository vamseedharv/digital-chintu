"""Integration tests for the admin panel's log viewer (043_Logging) —
GET /admin/logs and PATCH /admin/logs/level, both protected by the same
require_admin_session gate as every other /admin/* route besides
/admin/auth/*. See docs/features/043_Logging.md.
"""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.admin_auth_service import AdminAuthService
from app.services.log_service import LogService


def _install_admin_auth(client: TestClient, password: str | None = "hunter2") -> None:
    client.app.state.admin_auth_service = AdminAuthService(  # type: ignore[attr-defined]
        password, session_ttl_seconds=3600
    )


def _login(client: TestClient, password: str = "hunter2") -> None:
    response = client.post("/api/v1/admin/auth/login", json={"password": password})
    assert response.status_code == 200


def _install_log_service(client: TestClient, log_path: Path, lines: list[str]) -> None:
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    client.app.state.log_service = LogService(log_file_path=log_path)  # type: ignore[attr-defined]


_LINE = "2026-07-30 10:15:{sec:02d} | {level:<8s} | app.main | [-] | message {n}"


@pytest.fixture(autouse=True)
def _restore_root_logger_level() -> Iterator[None]:
    original = logging.getLogger().level
    yield
    logging.getLogger().setLevel(original)


# --- GET /admin/logs -------------------------------------------------------


def test_returns_401_with_no_cookie_at_all(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get("/api/v1/admin/logs")

    assert response.status_code == 401


def test_returns_401_when_the_admin_panel_is_not_configured_at_all(client: TestClient) -> None:
    _install_admin_auth(client, password=None)

    response = client.get("/api/v1/admin/logs")

    assert response.status_code == 401


def test_returns_recent_entries_newest_first_with_a_valid_session(
    client: TestClient, tmp_path: Path
) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_log_service(
        client,
        tmp_path / "backend.log",
        [
            _LINE.format(sec=1, level="INFO", n=1),
            _LINE.format(sec=2, level="INFO", n=2),
        ],
    )

    response = client.get("/api/v1/admin/logs")

    assert response.status_code == 200
    body = response.json()
    assert [e["message"] for e in body["entries"]] == ["message 2", "message 1"]


def test_response_includes_the_current_effective_level(client: TestClient, tmp_path: Path) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_log_service(client, tmp_path / "backend.log", [])
    logging.getLogger().setLevel("WARNING")

    response = client.get("/api/v1/admin/logs")

    assert response.json()["level"] == "WARNING"


def test_limit_query_param_caps_returned_entries(client: TestClient, tmp_path: Path) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_log_service(
        client,
        tmp_path / "backend.log",
        [_LINE.format(sec=i, level="INFO", n=i) for i in range(5)],
    )

    response = client.get("/api/v1/admin/logs", params={"limit": 2})

    assert response.status_code == 200
    assert len(response.json()["entries"]) == 2


def test_level_query_param_filters_entries(client: TestClient, tmp_path: Path) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_log_service(
        client,
        tmp_path / "backend.log",
        [
            _LINE.format(sec=1, level="INFO", n=1),
            _LINE.format(sec=2, level="ERROR", n=2),
        ],
    )

    response = client.get("/api/v1/admin/logs", params={"level": "ERROR"})

    assert response.status_code == 200
    entries = response.json()["entries"]
    assert len(entries) == 1
    assert entries[0]["message"] == "message 2"


def test_invalid_level_query_param_returns_422(client: TestClient, tmp_path: Path) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_log_service(client, tmp_path / "backend.log", [])

    response = client.get("/api/v1/admin/logs", params={"level": "VERBOSE"})

    assert response.status_code == 422


def test_limit_out_of_bounds_returns_422(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.get("/api/v1/admin/logs", params={"limit": 0})

    assert response.status_code == 422


# --- PATCH /admin/logs/level -------------------------------------------------


def test_update_level_returns_401_with_no_cookie(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.patch("/api/v1/admin/logs/level", json={"level": "DEBUG"})

    assert response.status_code == 401


def test_update_level_changes_the_running_process_level(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.patch("/api/v1/admin/logs/level", json={"level": "DEBUG"})

    assert response.status_code == 200
    assert response.json() == {"level": "DEBUG"}
    assert logging.getLogger().getEffectiveLevel() == logging.DEBUG


def test_update_level_rejects_an_invalid_level(client: TestClient) -> None:
    _install_admin_auth(client)
    _login(client)

    response = client.patch("/api/v1/admin/logs/level", json={"level": "VERBOSE"})

    assert response.status_code == 422


# --- request-id middleware (043_Logging closes BACKLOG's 004 gap) ---------


def test_every_response_carries_an_x_request_id_header(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert "X-Request-ID" in response.headers
    assert response.headers["X-Request-ID"]


def test_two_requests_get_different_request_ids(client: TestClient) -> None:
    first = client.get("/api/v1/health")
    second = client.get("/api/v1/health")

    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_a_request_writes_an_access_log_line_carrying_its_own_request_id(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/health")
    request_id = response.headers["X-Request-ID"]

    log_service: LogService = client.app.state.log_service  # type: ignore[attr-defined]
    entries = log_service.get_recent_entries(limit=50)

    matching = [e for e in entries if e.request_id == request_id]
    assert matching, f"no log entry found carrying request id {request_id!r}"
    assert "GET" in matching[0].message
    assert "/api/v1/health" in matching[0].message
