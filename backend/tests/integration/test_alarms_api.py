"""Integration tests for alarms (018_Alarms). See
docs/features/018_Alarms.md."""

import asyncio
from datetime import datetime, timedelta

from fastapi.testclient import TestClient


def test_create_returns_the_new_alarm(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday", "friday"]},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["label"] == "Wake up"
    assert body["time_of_day"] == "07:00:00"
    assert body["days_of_week"] == ["monday", "friday"]
    assert body["enabled"] is True
    assert body["last_fired_at"] is None
    assert isinstance(body["id"], int)


def test_create_can_start_disabled(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={
            "label": "Wake up",
            "time_of_day": "07:00:00",
            "days_of_week": ["monday"],
            "enabled": False,
        },
    )

    assert response.status_code == 201
    assert response.json()["enabled"] is False


def test_create_rejects_a_blank_label(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={"label": "   ", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    )

    assert response.status_code == 422


def test_create_rejects_an_overly_long_label(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={"label": "x" * 201, "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    )

    assert response.status_code == 422


def test_create_rejects_an_empty_days_of_week(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": []},
    )

    assert response.status_code == 422


def test_create_rejects_an_invalid_weekday_name(client: TestClient) -> None:
    response = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["someday"]},
    )

    assert response.status_code == 422


def test_get_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/alarms/999999")

    assert response.status_code == 404


def test_get_returns_a_created_alarm(client: TestClient) -> None:
    created = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    ).json()

    response = client.get(f"/api/v1/alarms/{created['id']}")

    assert response.status_code == 200
    assert response.json()["label"] == "Wake up"


def test_list_returns_every_created_alarm(client: TestClient) -> None:
    client.post(
        "/api/v1/alarms",
        json={"label": "first", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    )
    client.post(
        "/api/v1/alarms",
        json={"label": "second", "time_of_day": "08:00:00", "days_of_week": ["tuesday"]},
    )

    response = client.get("/api/v1/alarms")

    assert response.status_code == 200
    labels = {a["label"] for a in response.json()["alarms"]}
    assert labels == {"first", "second"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/alarms")

    assert response.status_code == 200
    assert response.json() == {"alarms": []}


def test_update_changes_only_the_provided_fields(client: TestClient) -> None:
    created = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    ).json()

    response = client.patch(f"/api/v1/alarms/{created['id']}", json={"label": "Wake up early"})

    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Wake up early"
    assert body["time_of_day"] == "07:00:00"


def test_update_can_toggle_enabled(client: TestClient) -> None:
    created = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    ).json()

    response = client.patch(f"/api/v1/alarms/{created['id']}", json={"enabled": False})

    assert response.status_code == 200
    assert response.json()["enabled"] is False


def test_update_rejects_an_empty_days_of_week(client: TestClient) -> None:
    created = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    ).json()

    response = client.patch(f"/api/v1/alarms/{created['id']}", json={"days_of_week": []})

    assert response.status_code == 422


def test_update_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/alarms/999999", json={"label": "whatever"})

    assert response.status_code == 404


def test_delete_removes_an_alarm(client: TestClient) -> None:
    created = client.post(
        "/api/v1/alarms",
        json={"label": "Wake up", "time_of_day": "07:00:00", "days_of_week": ["monday"]},
    ).json()

    delete_response = client.delete(f"/api/v1/alarms/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/alarms/{created['id']}")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/alarms/999999")

    assert response.status_code == 404


def test_openapi_schema_documents_the_alarms_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/alarms"]
    assert "post" in paths["/api/v1/alarms"]
    assert "get" in paths["/api/v1/alarms/{alarm_id}"]
    assert "patch" in paths["/api/v1/alarms/{alarm_id}"]
    assert "delete" in paths["/api/v1/alarms/{alarm_id}"]


def test_an_alarm_created_through_the_real_app_is_fired_by_the_real_scheduler_job(
    client: TestClient,
) -> None:
    """Proves the scheduler job registration end to end through the real
    app — mirrors test_reminders_api.py's own equivalent test. Uses a
    time-of-day a few seconds in the past (rather than a past absolute
    instant, since alarms recur by wall-clock time, not a fixed instant —
    see app/domain/alarms.py) covering every weekday, so it's due
    regardless of what day the suite runs on."""
    recent = (datetime.now() - timedelta(seconds=5)).replace(microsecond=0)
    created = client.post(
        "/api/v1/alarms",
        json={
            "label": "Wake up",
            "time_of_day": recent.time().isoformat(),
            "days_of_week": [
                "monday",
                "tuesday",
                "wednesday",
                "thursday",
                "friday",
                "saturday",
                "sunday",
            ],
        },
    ).json()

    alarm_runtime = client.app.state.alarm_runtime  # type: ignore[attr-defined]
    asyncio.run(alarm_runtime.check_due_alarms_now())

    response = client.get(f"/api/v1/alarms/{created['id']}")
    assert response.json()["last_fired_at"] is not None
