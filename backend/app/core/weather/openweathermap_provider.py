"""OpenWeatherMap-backed current conditions + short forecast
(023_Weather) — calls OpenWeatherMap's free-tier "Current Weather Data"
and "5 Day / 3 Hour Forecast" REST endpoints. See
docs/features/023_Weather.md's "Provider decision" for why OpenWeatherMap
was chosen: a genuinely free tier (1,000,000 calls/month, 60/minute, just
an email signup, no credit card — verified against OpenWeatherMap's own
pricing page) that still needs a real API key, unlike Open-Meteo (also
free, but keyless) — the whole point of this feature landing first in
Phase 5 was to prove out the new secrets-management mechanism
(app/services/secrets_service.py) against a genuine credential, which a
keyless provider couldn't exercise.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
hitting the live API — the same precedent
app/core/search/searxng_provider.py/app/core/calendar/ics_provider.py
already set for themselves.
"""

from datetime import UTC, datetime
from typing import Any, cast

import httpx

from app.domain.weather import (
    CurrentConditions,
    ForecastPeriod,
    WeatherProviderError,
    WeatherSnapshot,
)

_BASE_URL = "https://api.openweathermap.org/data/2.5"


def _extract_condition(entry: dict[str, Any]) -> tuple[str, str, str]:
    weather_list = entry.get("weather") or [{}]
    weather = weather_list[0] if weather_list else {}
    return (
        str(weather.get("main") or ""),
        str(weather.get("description") or ""),
        str(weather.get("icon") or ""),
    )


class OpenWeatherMapProvider:
    """Implements `app.domain.weather.WeatherProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def get_weather(
        self, *, location: str, api_key: str, forecast_periods: int
    ) -> WeatherSnapshot:
        current_payload = self._fetch("weather", location, api_key)
        forecast_payload = self._fetch("forecast", location, api_key)

        try:
            current = self._parse_current(current_payload)
            forecast = self._parse_forecast(forecast_payload, forecast_periods)
            resolved_location = self._resolve_location(current_payload)
        except (KeyError, TypeError, ValueError) as exc:
            raise WeatherProviderError(f"Malformed OpenWeatherMap response: {exc}") from exc

        return WeatherSnapshot(location=resolved_location, current=current, forecast=forecast)

    def _fetch(self, endpoint: str, location: str, api_key: str) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.get(
                    f"{_BASE_URL}/{endpoint}",
                    params={"q": location, "appid": api_key, "units": "metric"},
                )
                response.raise_for_status()
                return cast(dict[str, Any], response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise WeatherProviderError(f"OpenWeatherMap request failed: {exc}") from exc

    def _resolve_location(self, current_payload: dict[str, Any]) -> str:
        name = str(current_payload.get("name") or "").strip()
        country = str((current_payload.get("sys") or {}).get("country") or "").strip()
        if name and country:
            return f"{name}, {country}"
        return name or country

    def _parse_current(self, payload: dict[str, Any]) -> CurrentConditions:
        main = payload.get("main") or {}
        wind = payload.get("wind") or {}
        condition, description, icon = _extract_condition(payload)
        return CurrentConditions(
            temperature_c=float(main["temp"]),
            feels_like_c=float(main.get("feels_like", main["temp"])),
            condition=condition,
            description=description,
            humidity_pct=int(main.get("humidity", 0)),
            wind_speed_ms=float(wind.get("speed", 0.0)),
            icon=icon,
            observed_at=datetime.fromtimestamp(int(payload["dt"]), tz=UTC),
        )

    def _parse_forecast(
        self, payload: dict[str, Any], forecast_periods: int
    ) -> list[ForecastPeriod]:
        periods: list[ForecastPeriod] = []
        for entry in (payload.get("list") or [])[:forecast_periods]:
            main = entry.get("main") or {}
            condition, description, icon = _extract_condition(entry)
            periods.append(
                ForecastPeriod(
                    at=datetime.fromtimestamp(int(entry["dt"]), tz=UTC),
                    temperature_c=float(main["temp"]),
                    condition=condition,
                    description=description,
                    icon=icon,
                )
            )
        return periods
