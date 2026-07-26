from datetime import UTC, datetime

import pytest

from app.domain.weather import (
    CurrentConditions,
    WeatherProviderError,
    WeatherSnapshot,
)
from app.services.weather_service import WeatherService, WeatherUnavailable

_CURRENT = CurrentConditions(
    temperature_c=15.0,
    feels_like_c=14.0,
    condition="Clear",
    description="clear sky",
    humidity_pct=50,
    wind_speed_ms=2.0,
    icon="01d",
    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
)
_SNAPSHOT = WeatherSnapshot(location="London, GB", current=_CURRENT, forecast=[])


class _FakeProvider:
    def __init__(self, snapshot: WeatherSnapshot | None = None, *, raises: bool = False) -> None:
        self._snapshot = snapshot if snapshot is not None else _SNAPSHOT
        self._raises = raises
        self.last_call: dict[str, object] | None = None

    def get_weather(
        self, *, location: str, api_key: str, forecast_periods: int
    ) -> WeatherSnapshot:
        self.last_call = {
            "location": location,
            "api_key": api_key,
            "forecast_periods": forecast_periods,
        }
        if self._raises:
            raise WeatherProviderError("boom")
        return self._snapshot


def _service(provider: _FakeProvider, *, forecast_periods: int = 8) -> WeatherService:
    return WeatherService(provider, forecast_periods=forecast_periods)


def test_get_weather_returns_the_providers_snapshot() -> None:
    provider = _FakeProvider(_SNAPSHOT)
    service = _service(provider)

    snapshot = service.get_weather("London", "key123")

    assert snapshot == _SNAPSHOT


def test_get_weather_passes_the_configured_forecast_periods() -> None:
    provider = _FakeProvider()
    service = _service(provider, forecast_periods=4)

    service.get_weather("London", "key123")

    assert provider.last_call is not None
    assert provider.last_call["forecast_periods"] == 4
    assert provider.last_call["location"] == "London"
    assert provider.last_call["api_key"] == "key123"


def test_get_weather_raises_when_location_is_none() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(WeatherUnavailable, match="isn't configured"):
        service.get_weather(None, "key123")


def test_get_weather_raises_when_location_is_blank() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(WeatherUnavailable, match="isn't configured"):
        service.get_weather("   ", "key123")


def test_get_weather_raises_when_api_key_is_none() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(WeatherUnavailable, match="API key"):
        service.get_weather("London", None)


def test_get_weather_raises_when_api_key_is_empty() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(WeatherUnavailable, match="API key"):
        service.get_weather("London", "")


def test_get_weather_raises_weather_unavailable_when_the_provider_fails() -> None:
    provider = _FakeProvider(raises=True)
    service = _service(provider)

    with pytest.raises(WeatherUnavailable, match="Weather provider failed"):
        service.get_weather("London", "key123")


def test_get_weather_strips_the_location_before_passing_it_on() -> None:
    provider = _FakeProvider()
    service = _service(provider)

    service.get_weather("  London  ", "key123")

    assert provider.last_call is not None
    assert provider.last_call["location"] == "London"
