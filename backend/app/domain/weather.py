"""Domain-level concepts for weather (023_Weather) — framework-independent,
no httpx/Pydantic coupling. See docs/features/023_Weather.md.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class CurrentConditions:
    """A single observation of "right now" weather at the configured
    location."""

    temperature_c: float
    feels_like_c: float
    condition: str
    description: str
    humidity_pct: int
    wind_speed_ms: float
    icon: str
    observed_at: datetime


@dataclass(frozen=True)
class ForecastPeriod:
    """One point in the short-range forecast — OpenWeatherMap's free
    tier reports these in 3-hour steps (see
    app/core/weather/openweathermap_provider.py)."""

    at: datetime
    temperature_c: float
    condition: str
    description: str
    icon: str


@dataclass(frozen=True)
class WeatherSnapshot:
    """Current conditions plus a short forecast for one location, as
    returned by a single `WeatherProvider.get_weather()` call."""

    location: str
    current: CurrentConditions
    forecast: list[ForecastPeriod]


class WeatherProviderError(Exception):
    """Raised by a `WeatherProvider` implementation when a weather
    request fails (network error, bad response, invalid payload, unknown
    location, invalid API key). Caught by
    app/services/weather_service.py, never expected to escape it."""


class WeatherProvider(Protocol):
    """A pluggable weather backend — the interface
    app/services/weather_service.py depends on, so tests can inject a
    fake instead of hitting a real API. The only real implementation
    today is app/core/weather/openweathermap_provider.py's
    `OpenWeatherMapProvider`."""

    def get_weather(
        self, *, location: str, api_key: str, forecast_periods: int
    ) -> WeatherSnapshot: ...
