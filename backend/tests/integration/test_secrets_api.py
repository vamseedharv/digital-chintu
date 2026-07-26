"""Integration tests for the generic secrets-management introspection API
(groundwork for Phase 5 — see docs/architecture/06_SECURITY.md). `client`
(tests/conftest.py) constructs the app with no `SECRET_ENCRYPTION_KEY`
set, so `app.state.secret_encryptor` starts out `None`. Tests that need a
working encryptor install a real `FernetEncryptor` onto `app.state`
directly, mirroring test_calendar_api.py's `_install_fake_provider`
pattern for `app.state.calendar_service`.
"""

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.secrets.fernet_encryptor import FernetEncryptor


def _install_encryptor(client: TestClient) -> None:
    client.app.state.secret_encryptor = FernetEncryptor(  # type: ignore[attr-defined]
        Fernet.generate_key().decode("utf-8")
    )


def test_list_secrets_is_empty_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/secrets")

    assert response.status_code == 200
    assert response.json() == {"names": []}


def test_list_secrets_reports_stored_names_via_weather_api_key_endpoint(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    client.put("/api/v1/weather/api-key", json={"api_key": "abc123"})

    response = client.get("/api/v1/secrets")

    assert response.status_code == 200
    assert response.json() == {"names": ["weather_api_key"]}


def test_list_secrets_never_includes_the_plaintext_value(client: TestClient) -> None:
    _install_encryptor(client)
    client.put("/api/v1/weather/api-key", json={"api_key": "super-secret-value"})

    response = client.get("/api/v1/secrets")

    assert "super-secret-value" not in response.text


def test_delete_secret_removes_a_stored_name(client: TestClient) -> None:
    _install_encryptor(client)
    client.put("/api/v1/weather/api-key", json={"api_key": "abc123"})

    response = client.delete("/api/v1/secrets/weather_api_key")

    assert response.status_code == 204
    assert client.get("/api/v1/secrets").json() == {"names": []}


def test_delete_secret_is_idempotent_for_an_unknown_name(client: TestClient) -> None:
    response = client.delete("/api/v1/secrets/does_not_exist")

    assert response.status_code == 204


def test_delete_secret_works_even_without_an_encryption_key_configured(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    client.put("/api/v1/weather/api-key", json={"api_key": "abc123"})
    client.app.state.secret_encryptor = None  # type: ignore[attr-defined]

    response = client.delete("/api/v1/secrets/weather_api_key")

    assert response.status_code == 204


def test_openapi_schema_documents_the_secrets_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/secrets"]
    assert "delete" in paths["/api/v1/secrets/{name}"]
