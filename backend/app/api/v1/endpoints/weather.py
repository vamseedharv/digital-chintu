"""Current conditions + short forecast (023_Weather): a status endpoint,
the weather fetch itself, and dedicated write/clear endpoints for the
provider API key. The API key is a Secret (see
app/services/secrets_service.py), never a plain Setting, so it's never
read back in plaintext through any endpoint here — see
docs/architecture/06_SECURITY.md's "Secrets management" section. Mirrors
calendar.py's status+action split and its `CalendarUnavailable` -> `503`
pattern; the location itself is a plain, clearable Setting
(`weather_location`, see app/api/v1/endpoints/settings.py), resolved
fresh per request exactly like `google_calendar_ics_url`.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_secrets_service, get_settings_service
from app.core.validation import validate_short_text
from app.domain.weather import WeatherSnapshot
from app.services.secrets_service import SecretsService, SecretsUnavailable
from app.services.settings_service import SettingsService
from app.services.weather_service import WeatherService, WeatherUnavailable

router = APIRouter()

# The Secret's name in SecretsService's generic store — not a SettingKey,
# since an API key must never live in the plain-text settings table (see
# this module's own docstring).
WEATHER_API_KEY_SECRET_NAME = "weather_api_key"

_MAX_API_KEY_LENGTH = 200


class WeatherStatusResponse(BaseModel):
    available: bool


class CurrentConditionsResponse(BaseModel):
    temperature_c: float
    feels_like_c: float
    condition: str
    description: str
    humidity_pct: int
    wind_speed_ms: float
    icon: str
    observed_at: datetime


class ForecastPeriodResponse(BaseModel):
    at: datetime
    temperature_c: float
    condition: str
    description: str
    icon: str


class WeatherSnapshotResponse(BaseModel):
    location: str
    current: CurrentConditionsResponse
    forecast: list[ForecastPeriodResponse]


class WeatherApiKeyUpdate(BaseModel):
    api_key: str

    @field_validator("api_key")
    @classmethod
    def _valid_api_key(cls, value: str) -> str:
        return validate_short_text(value, "api_key", max_length=_MAX_API_KEY_LENGTH)


class WeatherApiKeyStatusResponse(BaseModel):
    configured: bool


def _to_response(snapshot: WeatherSnapshot) -> WeatherSnapshotResponse:
    return WeatherSnapshotResponse(
        location=snapshot.location,
        current=CurrentConditionsResponse(
            temperature_c=snapshot.current.temperature_c,
            feels_like_c=snapshot.current.feels_like_c,
            condition=snapshot.current.condition,
            description=snapshot.current.description,
            humidity_pct=snapshot.current.humidity_pct,
            wind_speed_ms=snapshot.current.wind_speed_ms,
            icon=snapshot.current.icon,
            observed_at=snapshot.current.observed_at,
        ),
        forecast=[
            ForecastPeriodResponse(
                at=period.at,
                temperature_c=period.temperature_c,
                condition=period.condition,
                description=period.description,
                icon=period.icon,
            )
            for period in snapshot.forecast
        ],
    )


def _has_api_key(secrets_service: SecretsService) -> bool:
    """Whether an API key is *stored* — not whether it's currently
    decryptable (mirrors `/calendar/status`'s own "configured, not a live
    check" precedent). Needs no encryption key of its own: listing names
    is a plain repository read, see SecretsService.list_secret_names()."""
    return WEATHER_API_KEY_SECRET_NAME in secrets_service.list_secret_names()


@router.get("/weather/status", response_model=WeatherStatusResponse)
def get_weather_status(
    settings_service: SettingsService = Depends(get_settings_service),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> WeatherStatusResponse:
    effective = settings_service.get_effective_settings()
    available = bool(effective.weather_location) and _has_api_key(secrets_service)
    return WeatherStatusResponse(available=available)


@router.get("/weather/current", response_model=WeatherSnapshotResponse)
def get_current_weather(
    request: Request,
    settings_service: SettingsService = Depends(get_settings_service),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> WeatherSnapshotResponse:
    effective = settings_service.get_effective_settings()
    weather_service: WeatherService = request.app.state.weather_service
    try:
        api_key = secrets_service.get_secret(WEATHER_API_KEY_SECRET_NAME)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    try:
        snapshot = weather_service.get_weather(effective.weather_location, api_key)
    except WeatherUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _to_response(snapshot)


@router.put("/weather/api-key", response_model=WeatherApiKeyStatusResponse)
def set_weather_api_key(
    body: WeatherApiKeyUpdate,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> WeatherApiKeyStatusResponse:
    try:
        secrets_service.set_secret(WEATHER_API_KEY_SECRET_NAME, body.api_key)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return WeatherApiKeyStatusResponse(configured=True)


@router.delete("/weather/api-key", status_code=204, response_model=None)
def delete_weather_api_key(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Idempotent, same reasoning as app/api/v1/endpoints/secrets.py's own
    # generic delete_secret — clearing an already-unset key isn't an
    # error.
    secrets_service.delete_secret(WEATHER_API_KEY_SECRET_NAME)
