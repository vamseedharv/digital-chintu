"""Integration tests for the mobile push-device registry
(038_Mobile_API) — see app/api/v1/endpoints/notifications.py's own
`/notifications/devices` routes and app/domain/push_devices.py's
docstring for why this is a registry only, with no actual push
delivery. Deliberately unauthenticated, same as every other endpoint
in this router.
"""

from fastapi.testclient import TestClient


def test_register_returns_the_stored_device(client: TestClient) -> None:
    response = client.post(
        "/api/v1/notifications/devices",
        json={"push_token": "token-1", "platform": "ios"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["push_token"] == "token-1"
    assert body["platform"] == "ios"
    assert isinstance(body["created_at"], str)


def test_register_rejects_an_unknown_platform(client: TestClient) -> None:
    response = client.post(
        "/api/v1/notifications/devices",
        json={"push_token": "token-1", "platform": "windows_phone"},
    )

    assert response.status_code == 422


def test_register_rejects_a_blank_push_token(client: TestClient) -> None:
    response = client.post(
        "/api/v1/notifications/devices",
        json={"push_token": "   ", "platform": "ios"},
    )

    assert response.status_code == 422


def test_registering_the_same_token_twice_upserts_rather_than_duplicating(
    client: TestClient,
) -> None:
    client.post(
        "/api/v1/notifications/devices", json={"push_token": "token-1", "platform": "ios"}
    )
    response = client.post(
        "/api/v1/notifications/devices", json={"push_token": "token-1", "platform": "android"}
    )

    assert response.status_code == 201
    assert response.json()["platform"] == "android"


def test_unregister_an_existing_device_returns_204(client: TestClient) -> None:
    client.post(
        "/api/v1/notifications/devices", json={"push_token": "token-1", "platform": "ios"}
    )

    response = client.delete("/api/v1/notifications/devices", params={"push_token": "token-1"})

    assert response.status_code == 204


def test_unregister_an_unknown_device_still_returns_204(client: TestClient) -> None:
    # Idempotent, same posture app/api/v1/endpoints/admin.py's own
    # logout endpoint already established for itself.
    response = client.delete(
        "/api/v1/notifications/devices", params={"push_token": "never-registered"}
    )

    assert response.status_code == 204


def test_openapi_schema_documents_the_devices_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "post" in paths["/api/v1/notifications/devices"]
    assert "delete" in paths["/api/v1/notifications/devices"]
