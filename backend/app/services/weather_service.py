"""Business logic for weather (023_Weather): validates the configured
location, delegates to a pluggable `WeatherProvider`, and turns "not
configured" (no location, or no API key) or "the provider failed" into a
single `WeatherUnavailable` a caller (the REST endpoint) can catch and
react to however fits its own context — mirrors
app/services/calendar_service.py's `CalendarUnavailable` shape, including
its "location/api key are per-request, DB-backed inputs, not held by
this service" split: `weather_location` is a Setting and the API key is
a Secret, both of which can change between one call and the next (see
app/api/v1/endpoints/weather.py).
"""

import logging

from app.core.validation import validate_short_text
from app.domain.weather import WeatherProvider, WeatherProviderError, WeatherSnapshot

logger = logging.getLogger(__name__)

_MAX_LOCATION_LENGTH = 200


class WeatherUnavailable(Exception):
    """No location is configured, no API key is configured, or the
    configured provider failed to respond. Always fails soft — never
    raised past this module without being deliberately caught by a
    caller."""


class WeatherService:
    def __init__(self, provider: WeatherProvider, *, forecast_periods: int) -> None:
        self._provider = provider
        self._forecast_periods = forecast_periods

    def get_weather(self, location: str | None, api_key: str | None) -> WeatherSnapshot:
        if not location or not location.strip():
            raise WeatherUnavailable(
                "Weather isn't configured — add your location in Settings."
            )
        if not api_key:
            raise WeatherUnavailable(
                "Weather isn't configured — add an OpenWeatherMap API key in Settings."
            )
        validated_location = validate_short_text(
            location, "location", max_length=_MAX_LOCATION_LENGTH
        )
        try:
            return self._provider.get_weather(
                location=validated_location,
                api_key=api_key,
                forecast_periods=self._forecast_periods,
            )
        except WeatherProviderError as exc:
            logger.exception("Weather provider failed")
            raise WeatherUnavailable(f"Weather provider failed: {exc}") from exc
