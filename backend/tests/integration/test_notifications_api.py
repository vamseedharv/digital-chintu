"""Integration tests for the in-app notification center (029_Notifications).
There is deliberately no public "create a notification" REST endpoint —
notifications are only ever produced by a backend feature pushing through
`NotificationSink` (see app/domain/notifications.py) — so these tests
create real notifications the same way production does: by making a
017_Reminders/018_Alarms reminder/alarm actually due and running the real
scheduler sweep, proving both the notification-center API surface *and*
017/018's wiring onto the real sink (not their old logging stand-in) in
one pass. See docs/features/029_Notifications.md.
"""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

_REMIND_AT = "2026-01-01T09:00:00Z"


def _fire_a_reminder(client: TestClient) -> dict[str, object]:
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    client.post("/api/v1/reminders", json={"title": "Buy milk", "remind_at": past})

    reminder_runtime = client.app.state.reminder_runtime  # type: ignore[attr-defined]
    asyncio.run(reminder_runtime.check_due_reminders_now())

    notifications = client.get("/api/v1/notifications").json()["notifications"]
    assert notifications, "expected the fired reminder to have recorded a notification"
    return notifications[0]  # type: ignore[no-any-return]


def test_list_returns_an_empty_history_when_nothing_has_fired(client: TestClient) -> None:
    response = client.get("/api/v1/notifications")

    assert response.status_code == 200
    assert response.json() == {"notifications": [], "unread_count": 0}


def test_a_fired_reminder_appears_in_notification_history(client: TestClient) -> None:
    notification = _fire_a_reminder(client)

    assert notification["title"] == "Buy milk"
    assert notification["source"] == "reminder"
    assert notification["read"] is False
    assert notification["read_at"] is None
    assert isinstance(notification["id"], int)

    listing = client.get("/api/v1/notifications").json()
    assert listing["unread_count"] == 1


def test_a_fired_alarm_appears_in_notification_history_with_source_alarm(
    client: TestClient,
) -> None:
    # A time-of-day a few seconds in the past, covering every weekday —
    # same approach test_alarms_api.py's own end-to-end firing test uses,
    # so this is due regardless of what day the suite runs on.
    recent = (datetime.now() - timedelta(seconds=5)).replace(microsecond=0)
    client.post(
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
    )

    alarm_runtime = client.app.state.alarm_runtime  # type: ignore[attr-defined]
    asyncio.run(alarm_runtime.check_due_alarms_now())

    notifications = client.get("/api/v1/notifications").json()["notifications"]
    alarm_notifications = [n for n in notifications if n["source"] == "alarm"]
    assert len(alarm_notifications) == 1
    assert alarm_notifications[0]["title"] == "Wake up"


def test_mark_read_sets_read_true(client: TestClient) -> None:
    notification = _fire_a_reminder(client)

    response = client.patch(f"/api/v1/notifications/{notification['id']}", json={"read": True})

    assert response.status_code == 200
    assert response.json()["read"] is True
    assert client.get("/api/v1/notifications").json()["unread_count"] == 0


def test_mark_read_false_marks_it_unread_again(client: TestClient) -> None:
    notification = _fire_a_reminder(client)
    client.patch(f"/api/v1/notifications/{notification['id']}", json={"read": True})

    response = client.patch(f"/api/v1/notifications/{notification['id']}", json={"read": False})

    assert response.status_code == 200
    assert response.json()["read"] is False


def test_mark_read_defaults_to_true_when_omitted(client: TestClient) -> None:
    notification = _fire_a_reminder(client)

    response = client.patch(f"/api/v1/notifications/{notification['id']}", json={})

    assert response.status_code == 200
    assert response.json()["read"] is True


def test_mark_read_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/notifications/999999", json={"read": True})

    assert response.status_code == 404


def test_read_all_marks_every_unread_notification(client: TestClient) -> None:
    _fire_a_reminder(client)
    client.post("/api/v1/reminders", json={"title": "second", "remind_at": _REMIND_AT})

    response = client.post("/api/v1/notifications/read-all")

    assert response.status_code == 204
    assert client.get("/api/v1/notifications").json()["unread_count"] == 0


def test_delete_removes_a_notification(client: TestClient) -> None:
    notification = _fire_a_reminder(client)

    delete_response = client.delete(f"/api/v1/notifications/{notification['id']}")
    assert delete_response.status_code == 204

    remaining = client.get("/api/v1/notifications").json()["notifications"]
    assert remaining == []


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/notifications/999999")

    assert response.status_code == 404


def test_clear_all_removes_every_notification(client: TestClient) -> None:
    _fire_a_reminder(client)

    response = client.delete("/api/v1/notifications")

    assert response.status_code == 204
    assert client.get("/api/v1/notifications").json()["notifications"] == []


def test_openapi_schema_documents_the_notifications_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/notifications"]
    assert "delete" in paths["/api/v1/notifications"]
    assert "patch" in paths["/api/v1/notifications/{notification_id}"]
    assert "delete" in paths["/api/v1/notifications/{notification_id}"]
    assert "post" in paths["/api/v1/notifications/read-all"]


def test_a_fired_reminder_is_pushed_live_over_the_notifications_websocket(
    client: TestClient,
) -> None:
    with client.websocket_connect("/api/v1/ws/notifications") as ws:
        past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
        client.post("/api/v1/reminders", json={"title": "Buy milk", "remind_at": past})
        reminder_runtime = client.app.state.reminder_runtime  # type: ignore[attr-defined]
        asyncio.run(reminder_runtime.check_due_reminders_now())

        message = ws.receive_json()

    assert message["type"] == "notification"
    assert message["title"] == "Buy milk"
    assert message["source"] == "reminder"
    assert message["read_at"] is None


def test_disconnecting_does_not_crash_a_later_broadcast(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/ws/notifications") as ws:
        ws.close()

    # The socket above is now closed. A subsequent fired reminder must not
    # raise just because a stale connection was left registered —
    # NotificationBroadcaster.broadcast drops send failures silently, same
    # as ConversationRuntime._broadcast.
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    client.post("/api/v1/reminders", json={"title": "Buy milk", "remind_at": past})
    reminder_runtime = client.app.state.reminder_runtime  # type: ignore[attr-defined]
    asyncio.run(reminder_runtime.check_due_reminders_now())  # must not raise


# --- Origin check (040_Web_App) -------------------------------------------


def test_rejects_a_handshake_from_a_disallowed_origin(client: TestClient) -> None:
    # Same reasoning as test_conversation_api.py's own version of this
    # test — CORSMiddleware doesn't cover WebSocket routes at all.
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/api/v1/ws/notifications", headers={"origin": "http://evil.example"}
        ),
    ):
        pass

    assert exc_info.value.code == 1008


def test_accepts_a_handshake_from_an_allowed_origin(client: TestClient) -> None:
    with client.websocket_connect(
        "/api/v1/ws/notifications", headers={"origin": "http://localhost:5173"}
    ) as ws:
        ws.close()
