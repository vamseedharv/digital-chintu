from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from app.core.weather.openweathermap_provider import OpenWeatherMapProvider
from app.domain.weather import WeatherProviderError

_CURRENT_PAYLOAD = {
    "weather": [{"main": "Clouds", "description": "scattered clouds", "icon": "03d"}],
    "main": {"temp": 15.2, "feels_like": 14.6, "humidity": 72},
    "wind": {"speed": 3.6},
    "dt": 1735732800,
    "name": "London",
    "sys": {"country": "GB"},
    "cod": 200,
}

_FORECAST_PAYLOAD = {
    "list": [
        {
            "dt": 1735743600,
            "main": {"temp": 14.1},
            "weather": [{"main": "Rain", "description": "light rain", "icon": "10d"}],
        },
        {
            "dt": 1735754400,
            "main": {"temp": 12.8},
            "weather": [{"main": "Clear", "description": "clear sky", "icon": "01n"}],
        },
        {
            "dt": 1735765200,
            "main": {"temp": 11.0},
            "weather": [{"main": "Clear", "description": "clear sky", "icon": "01n"}],
        },
    ],
    "city": {"name": "London", "country": "GB"},
    "cod": "200",
}


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> OpenWeatherMapProvider:
    transport = httpx.MockTransport(handler)
    return OpenWeatherMapProvider(timeout_seconds=timeout_seconds, transport=transport)


def _handler_returning(
    current: dict[str, Any], forecast: dict[str, Any]
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/weather"):
            return httpx.Response(200, json=current)
        return httpx.Response(200, json=forecast)

    return handler


def test_get_weather_returns_current_conditions() -> None:
    provider = _provider(_handler_returning(_CURRENT_PAYLOAD, _FORECAST_PAYLOAD))

    snapshot = provider.get_weather(location="London", api_key="key123", forecast_periods=8)

    assert snapshot.current.temperature_c == 15.2
    assert snapshot.current.feels_like_c == 14.6
    assert snapshot.current.condition == "Clouds"
    assert snapshot.current.description == "scattered clouds"
    assert snapshot.current.humidity_pct == 72
    assert snapshot.current.wind_speed_ms == 3.6
    assert snapshot.current.icon == "03d"
    assert snapshot.current.observed_at == datetime.fromtimestamp(1735732800, tz=UTC)


def test_get_weather_resolves_location_from_name_and_country() -> None:
    provider = _provider(_handler_returning(_CURRENT_PAYLOAD, _FORECAST_PAYLOAD))

    snapshot = provider.get_weather(location="London", api_key="key123", forecast_periods=8)

    assert snapshot.location == "London, GB"


def test_get_weather_returns_the_forecast_periods_in_order() -> None:
    provider = _provider(_handler_returning(_CURRENT_PAYLOAD, _FORECAST_PAYLOAD))

    snapshot = provider.get_weather(location="London", api_key="key123", forecast_periods=8)

    assert len(snapshot.forecast) == 3
    assert snapshot.forecast[0].temperature_c == 14.1
    assert snapshot.forecast[0].condition == "Rain"
    assert snapshot.forecast[0].description == "light rain"
    assert snapshot.forecast[0].icon == "10d"
    assert snapshot.forecast[0].at == datetime.fromtimestamp(1735743600, tz=UTC)


def test_get_weather_truncates_the_forecast_to_the_requested_period_count() -> None:
    provider = _provider(_handler_returning(_CURRENT_PAYLOAD, _FORECAST_PAYLOAD))

    snapshot = provider.get_weather(location="London", api_key="key123", forecast_periods=2)

    assert len(snapshot.forecast) == 2


def test_get_weather_sends_the_api_key_and_location_as_query_params() -> None:
    seen_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.update(dict(request.url.params))
        if request.url.path.endswith("/weather"):
            return httpx.Response(200, json=_CURRENT_PAYLOAD)
        return httpx.Response(200, json=_FORECAST_PAYLOAD)

    provider = _provider(handler)

    provider.get_weather(location="Paris,FR", api_key="secret-key", forecast_periods=8)

    assert seen_params["q"] == "Paris,FR"
    assert seen_params["appid"] == "secret-key"
    assert seen_params["units"] == "metric"


def test_get_weather_raises_provider_error_on_401_unauthorized() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"cod": 401, "message": "Invalid API key"})

    provider = _provider(handler)

    with pytest.raises(WeatherProviderError, match="request failed"):
        provider.get_weather(location="London", api_key="bad-key", forecast_periods=8)


def test_get_weather_raises_provider_error_on_404_unknown_location() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"cod": "404", "message": "city not found"})

    provider = _provider(handler)

    with pytest.raises(WeatherProviderError, match="request failed"):
        provider.get_weather(location="Nowhereville", api_key="key123", forecast_periods=8)


def test_get_weather_raises_provider_error_on_network_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    provider = _provider(handler)

    with pytest.raises(WeatherProviderError, match="request failed"):
        provider.get_weather(location="London", api_key="key123", forecast_periods=8)


def test_get_weather_raises_provider_error_on_malformed_json() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json")

    provider = _provider(handler)

    with pytest.raises(WeatherProviderError, match="request failed"):
        provider.get_weather(location="London", api_key="key123", forecast_periods=8)


def test_get_weather_raises_provider_error_when_current_payload_is_missing_expected_fields() -> (
    None
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/weather"):
            return httpx.Response(200, json={"main": {}})
        return httpx.Response(200, json=_FORECAST_PAYLOAD)

    provider = _provider(handler)

    with pytest.raises(WeatherProviderError, match="Malformed OpenWeatherMap response"):
        provider.get_weather(location="London", api_key="key123", forecast_periods=8)
