"""REST surface for the Home Assistant plugin (041_Home_Assistant):
a status endpoint, entity listing, a generic service-call endpoint, and
dedicated write/clear endpoints for the long-lived access token. The
token is a Secret (see app/services/secrets_service.py), never a plain
Setting, so it's never read back in plaintext through any endpoint here
— see docs/architecture/06_SECURITY.md's "Secrets management" section.
Mirrors app/api/v1/endpoints/weather.py's status+action split and its
`WeatherUnavailable` -> `503` pattern almost exactly; the instance base
URL itself is a plain, clearable Setting (`homeassistant_base_url`, see
app/api/v1/endpoints/settings.py), resolved fresh per request exactly
like `weather_location`.

Mounted at `/api/v1/plugins/home-assistant` by the plugin framework
(see plugin.py) — every route below is written as if it were a normal
core endpoint module (same `Depends(get_settings_service)`/
`Depends(get_secrets_service)` core dependencies, same request/response
shape conventions), demonstrating that a plugin's router needs no
special treatment to fit this app's existing API conventions. See
docs/architecture/05_PLUGIN_SDK.md's "Learnings from 041_Home_Assistant"
for the one thing that *did* need a real SDK fix (sibling-module
imports), which this file relies on via its own `from .domain import
...`/`from .service import ...`.
"""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_secrets_service, get_settings_service
from app.core.config import get_settings
from app.core.validation import validate_short_text
from app.services.secrets_service import SecretsService, SecretsUnavailable
from app.services.settings_service import SettingsService

from .domain import HAEntity
from .provider import HomeAssistantApiProvider
from .service import HomeAssistantService, HomeAssistantUnavailable

router = APIRouter()

# A module-level singleton, not `app.state` — a plugin's `on_startup()`
# receives no reference to the FastAPI `app` instance (see
# app/core/plugins.py's `Plugin` contract), so it has no way to attach
# anything to `app.state` the way a core feature's own `create_app()`
# code does. Static config only (no DB access, no per-request state —
# `homeassistant_max_entities`/`homeassistant_timeout_seconds` are
# env-only deployment knobs), so a plain module-level construction is
# both correct and simple; the base URL/token themselves are resolved
# fresh per request below, same as every core integration's own
# Setting/Secret split. See docs/architecture/05_PLUGIN_SDK.md's
# "Learnings from 041_Home_Assistant" for the full reasoning, including
# why this wasn't worth changing the Plugin contract over.
_settings = get_settings()
_service = HomeAssistantService(
    HomeAssistantApiProvider(timeout_seconds=_settings.homeassistant_timeout_seconds),
    max_entities=_settings.homeassistant_max_entities,
)


def get_home_assistant_service() -> HomeAssistantService:
    """Returns the current `_service` singleton above — a plain function,
    not a captured value, so a caller resolving it fresh each time (e.g.
    plugin.py's `register_intents()`, see that module's own comment) sees
    whatever instance this module currently holds, including one a test
    swaps in via `router_module._service = ...` after this module was
    first imported (see this module's own docstring on why `_service` is
    a singleton in the first place)."""
    return _service

# The Secret's name in SecretsService's generic store — not a SettingKey,
# since a long-lived access token must never live in the plain-text
# settings table (see this module's own docstring).
HOMEASSISTANT_TOKEN_SECRET_NAME = "homeassistant_token"

_MAX_TOKEN_LENGTH = 2000  # Home Assistant's own tokens are JWTs; generous but bounded.
_MAX_DOMAIN_LENGTH = 50
_MAX_SERVICE_LENGTH = 50


class HomeAssistantStatusResponse(BaseModel):
    available: bool


class HAEntityResponse(BaseModel):
    entity_id: str
    domain: str
    friendly_name: str | None
    state: str
    last_changed: datetime


class HAEntityListResponse(BaseModel):
    entities: list[HAEntityResponse]


class ServiceCallRequest(BaseModel):
    entity_id: str | None = None
    data: dict[str, Any] | None = None


class TokenUpdate(BaseModel):
    token: str

    @field_validator("token")
    @classmethod
    def _valid_token(cls, value: str) -> str:
        return validate_short_text(value, "token", max_length=_MAX_TOKEN_LENGTH)


class TokenStatusResponse(BaseModel):
    configured: bool


def _has_token(secrets_service: SecretsService) -> bool:
    """Whether a token is *stored* — not whether it's currently
    decryptable (mirrors weather.py's own `/weather/status` "configured,
    not a live check" precedent)."""
    return HOMEASSISTANT_TOKEN_SECRET_NAME in secrets_service.list_secret_names()


def _to_response(entity: HAEntity) -> HAEntityResponse:
    return HAEntityResponse(
        entity_id=entity.entity_id,
        domain=entity.domain,
        friendly_name=entity.friendly_name,
        state=entity.state,
        last_changed=entity.last_changed,
    )


def _resolve_token(secrets_service: SecretsService) -> str | None:
    try:
        return secrets_service.get_secret(HOMEASSISTANT_TOKEN_SECRET_NAME)
    except SecretsUnavailable:
        return None


@router.get("/status", response_model=HomeAssistantStatusResponse)
def get_status(
    settings_service: SettingsService = Depends(get_settings_service),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> HomeAssistantStatusResponse:
    effective = settings_service.get_effective_settings()
    available = bool(effective.homeassistant_base_url) and _has_token(secrets_service)
    return HomeAssistantStatusResponse(available=available)


@router.get("/entities", response_model=HAEntityListResponse)
def list_entities(
    domain: str | None = Query(default=None, max_length=_MAX_DOMAIN_LENGTH),
    settings_service: SettingsService = Depends(get_settings_service),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> HAEntityListResponse:
    effective = settings_service.get_effective_settings()
    token = _resolve_token(secrets_service)
    try:
        entities = _service.list_entities(
            effective.homeassistant_base_url, token, domain=domain
        )
    except HomeAssistantUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return HAEntityListResponse(entities=[_to_response(e) for e in entities])


@router.post("/services/{domain}/{service_name}", status_code=204, response_model=None)
def call_service(
    domain: str,
    service_name: str,
    body: ServiceCallRequest,
    settings_service: SettingsService = Depends(get_settings_service),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    effective = settings_service.get_effective_settings()
    token = _resolve_token(secrets_service)
    try:
        _service.call_service(
            effective.homeassistant_base_url,
            token,
            domain=domain,
            service=service_name,
            entity_id=body.entity_id,
            data=body.data,
        )
    except HomeAssistantUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.put("/token", response_model=TokenStatusResponse)
def set_token(
    body: TokenUpdate,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> TokenStatusResponse:
    try:
        secrets_service.set_secret(HOMEASSISTANT_TOKEN_SECRET_NAME, body.token)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return TokenStatusResponse(configured=True)


@router.delete("/token", status_code=204, response_model=None)
def delete_token(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Idempotent, same reasoning as app/api/v1/endpoints/secrets.py's own
    # generic delete_secret — clearing an already-unset token isn't an
    # error.
    secrets_service.delete_secret(HOMEASSISTANT_TOKEN_SECRET_NAME)
