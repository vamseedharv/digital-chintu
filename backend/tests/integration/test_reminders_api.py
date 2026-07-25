"""Integration tests for reminders (017_Reminders). See
docs/features/017_Reminders.md."""

import asyncio
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

_REMIND_AT = "2026-01-01T09:00:00Z"


def test_create_returns_the_new_reminder(client: TestClient) -> None:
    response = client.post(
        "/api/v1/reminders",
        json={"title": "Buy milk", "description": "2%", "remind_at": _REMIND_AT},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Buy milk"
    assert body["description"] == "2%"
    assert body["remind_at"] == "2026-01-01T09:00:00Z"
    assert body["completed"] is False
    assert body["fired_at"] is None
    assert isinstance(body["id"], int)


def test_create_without_a_description_stores_null(client: TestClient) -> None:
    response = client.post("/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT})

    assert response.status_code == 201
    assert response.json()["description"] is None


def test_create_rejects_a_blank_title(client: TestClient) -> None:
    response = client.post("/api/v1/reminders", json={"title": "   ", "remind_at": _REMIND_AT})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_title(client: TestClient) -> None:
    response = client.post("/api/v1/reminders", json={"title": "x" * 201, "remind_at": _REMIND_AT})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_description(client: TestClient) -> None:
    # Description length is only validated at the service layer (see
    # reminder_service.py's own docstring on why) — this proves the
    # endpoint still converts that ValueError into a 422, not a 500.
    response = client.post(
        "/api/v1/reminders",
        json={"title": "Buy milk", "description": "x" * 2001, "remind_at": _REMIND_AT},
    )

    assert response.status_code == 422


def test_create_rejects_a_naive_remind_at(client: TestClient) -> None:
    response = client.post(
        "/api/v1/reminders",
        json={"title": "Buy milk", "remind_at": "2026-01-01T09:00:00"},
    )

    assert response.status_code == 422


def test_get_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/reminders/999999")

    assert response.status_code == 404


def test_get_returns_a_created_reminder(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT}
    ).json()

    response = client.get(f"/api/v1/reminders/{created['id']}")

    assert response.status_code == 200
    assert response.json()["title"] == "Buy milk"


def test_list_returns_every_created_reminder(client: TestClient) -> None:
    client.post("/api/v1/reminders", json={"title": "first", "remind_at": _REMIND_AT})
    client.post("/api/v1/reminders", json={"title": "second", "remind_at": _REMIND_AT})

    response = client.get("/api/v1/reminders")

    assert response.status_code == 200
    titles = {r["title"] for r in response.json()["reminders"]}
    assert titles == {"first", "second"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/reminders")

    assert response.status_code == 200
    assert response.json() == {"reminders": []}


def test_update_changes_only_the_provided_fields(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders",
        json={"title": "Buy milk", "description": "2%", "remind_at": _REMIND_AT},
    ).json()

    response = client.patch(f"/api/v1/reminders/{created['id']}", json={"title": "Buy oat milk"})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Buy oat milk"
    assert body["description"] == "2%"


def test_update_can_mark_a_reminder_completed(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT}
    ).json()

    response = client.patch(f"/api/v1/reminders/{created['id']}", json={"completed": True})

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_update_rejects_a_naive_remind_at(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT}
    ).json()

    response = client.patch(
        f"/api/v1/reminders/{created['id']}",
        json={"remind_at": "2026-01-02T09:00:00"},
    )

    assert response.status_code == 422


def test_update_rejects_an_overly_long_description(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT}
    ).json()

    response = client.patch(f"/api/v1/reminders/{created['id']}", json={"description": "x" * 2001})

    assert response.status_code == 422


def test_update_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/reminders/999999", json={"title": "whatever"})

    assert response.status_code == 404


def test_delete_removes_a_reminder(client: TestClient) -> None:
    created = client.post(
        "/api/v1/reminders", json={"title": "Buy milk", "remind_at": _REMIND_AT}
    ).json()

    delete_response = client.delete(f"/api/v1/reminders/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/reminders/{created['id']}")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/reminders/999999")

    assert response.status_code == 404


def test_openapi_schema_documents_the_reminders_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/reminders"]
    assert "post" in paths["/api/v1/reminders"]
    assert "get" in paths["/api/v1/reminders/{reminder_id}"]
    assert "patch" in paths["/api/v1/reminders/{reminder_id}"]
    assert "delete" in paths["/api/v1/reminders/{reminder_id}"]


def test_a_reminder_created_through_the_real_app_is_fired_by_the_real_scheduler_job(
    client: TestClient,
) -> None:
    """Proves 017's own deliverable — "scheduler job registration +
    persistence-survives-restart verification" — end to end through the
    real app: creates a reminder due in the past via the REST API, runs
    the real ReminderRuntime's sweep function directly (rather than
    waiting for a real interval to elapse), and confirms it comes back
    fired. See docs/features/017_Reminders.md's Manual QA for the
    equivalent restart-survival check against a real dev process."""
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    created = client.post("/api/v1/reminders", json={"title": "Buy milk", "remind_at": past}).json()

    reminder_runtime = client.app.state.reminder_runtime  # type: ignore[attr-defined]
    asyncio.run(reminder_runtime.check_due_reminders_now())

    response = client.get(f"/api/v1/reminders/{created['id']}")
    assert response.json()["fired_at"] is not None
