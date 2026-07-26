"""Integration tests for weather (023_Weather). See
docs/features/023_Weather.md. `client` (tests/conftest.py) constructs the
app with no `SECRET_ENCRYPTION_KEY`/`weather_location` configured, so
`GET /api/v1/weather/status` starts out unavailable. Tests that need real
weather data install a real `FernetEncryptor` (mirroring
test_secrets_api.py's own `_install_encryptor`), set the location via the
Settings API, set the API key via `PUT /api/v1/weather/api-key`, and swap
`app.state.weather_service` for one backed by `_FakeProvider` — mirroring
test_calendar_api.py's exact pattern for `app.state.calendar_service`.
"""

from datetime import UTC, datetime

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.domain.weather import (
    CurrentConditions,
    ForecastPeriod,
    WeatherProviderError,
    WeatherSnapshot,
)
from app.services.weather_service import WeatherService

_SNAPSHOT = WeatherSnapshot(
    location="London, GB",
    current=CurrentConditions(
        temperature_c=15.0,
        feels_like_c=14.0,
        condition="Clear",
        description="clear sky",
        humidity_pct=50,
        wind_speed_ms=2.0,
        icon="01d",
        observed_at=datetime(2026, 2, 1, 12, 0, tzinfo=UTC),
    ),
    forecast=[
        ForecastPeriod(
            at=datetime(2026, 2, 1, 15, 0, tzinfo=UTC),
            temperature_c=14.0,
            condition="Clouds",
            description="scattered clouds",
            icon="03d",
        )
    ],
)


class _FakeProvider:
    def __init__(self, snapshot: WeatherSnapshot | None = None, *, raises: bool = False) -> None:
        self._snapshot = snapshot if snapshot is not None else _SNAPSHOT
        self._raises = raises

    def get_weather(
        self, *, location: str, api_key: str, forecast_periods: int
    ) -> WeatherSnapshot:
        if self._raises:
            raise WeatherProviderError("boom")
        return self._snapshot


def _install_fake_provider(
    client: TestClient, snapshot: WeatherSnapshot | None = None, *, raises: bool = False
) -> None:
    client.app.state.weather_service = WeatherService(  # type: ignore[attr-defined]
        _FakeProvider(snapshot, raises=raises), forecast_periods=8
    )


def _install_encryptor(client: TestClient) -> None:
    client.app.state.secret_encryptor = FernetEncryptor(  # type: ignore[attr-defined]
        Fernet.generate_key().decode("utf-8")
    )


def _configure_location(client: TestClient, location: str = "London,GB") -> None:
    response = client.patch("/api/v1/settings", json={"weather_location": location})
    assert response.status_code == 200


def _configure_api_key(client: TestClient, api_key: str = "abc123") -> None:
    response = client.put("/api/v1/weather/api-key", json={"api_key": api_key})
    assert response.status_code == 200


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/weather/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_unavailable_when_only_location_is_configured(client: TestClient) -> None:
    _configure_location(client)

    response = client.get("/api/v1/weather/status")

    assert response.json() == {"available": False}


def test_status_reports_unavailable_when_only_api_key_is_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)

    response = client.get("/api/v1/weather/status")

    assert response.json() == {"available": False}


def test_status_reports_available_once_both_location_and_api_key_are_configured(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_location(client)
    _configure_api_key(client)

    response = client.get("/api/v1/weather/status")

    assert response.json() == {"available": True}


def test_current_returns_503_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/weather/current")

    assert response.status_code == 503


def test_current_returns_503_when_api_key_is_missing(client: TestClient) -> None:
    _configure_location(client)

    response = client.get("/api/v1/weather/current")

    assert response.status_code == 503


def test_current_returns_the_configured_providers_snapshot(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_location(client)
    _configure_api_key(client)
    _install_fake_provider(client, _SNAPSHOT)

    response = client.get("/api/v1/weather/current")

    assert response.status_code == 200
    body = response.json()
    assert body["location"] == "London, GB"
    assert body["current"]["temperature_c"] == 15.0
    assert body["current"]["condition"] == "Clear"
    assert len(body["forecast"]) == 1
    assert body["forecast"][0]["temperature_c"] == 14.0


def test_current_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_location(client)
    _configure_api_key(client)
    _install_fake_provider(client, raises=True)

    response = client.get("/api/v1/weather/current")

    assert response.status_code == 503


def test_set_api_key_returns_503_when_no_encryption_key_is_configured(client: TestClient) -> None:
    response = client.put("/api/v1/weather/api-key", json={"api_key": "abc123"})

    assert response.status_code == 503


def test_set_api_key_succeeds_once_encryption_is_configured(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put("/api/v1/weather/api-key", json={"api_key": "abc123"})

    assert response.status_code == 200
    assert response.json() == {"configured": True}


def test_set_api_key_rejects_a_blank_value(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put("/api/v1/weather/api-key", json={"api_key": "   "})

    assert response.status_code == 422


def test_delete_api_key_clears_a_configured_key(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)

    response = client.delete("/api/v1/weather/api-key")

    assert response.status_code == 204
    assert client.get("/api/v1/secrets").json() == {"names": []}


def test_delete_api_key_is_idempotent_when_nothing_was_configured(client: TestClient) -> None:
    response = client.delete("/api/v1/weather/api-key")

    assert response.status_code == 204


def test_the_api_key_is_never_returned_by_any_weather_endpoint(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_location(client)
    _configure_api_key(client, "super-secret-value")
    _install_fake_provider(client, _SNAPSHOT)

    status_response = client.get("/api/v1/weather/status")
    current_response = client.get("/api/v1/weather/current")

    assert "super-secret-value" not in status_response.text
    assert "super-secret-value" not in current_response.text


def test_openapi_schema_documents_the_weather_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/weather/status"]
    assert "get" in paths["/api/v1/weather/current"]
    assert "put" in paths["/api/v1/weather/api-key"]
    assert "delete" in paths["/api/v1/weather/api-key"]
