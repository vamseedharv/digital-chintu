"""Voice/intent-router integration for the Home Assistant plugin
(042_Device_Control) — "turn on/off <device>" utterances resolved
against the configured instance's light/switch entities, plus a
domain-wide "turn on/off the lights" shortcut. Builds entirely on
041_Home_Assistant's REST integration as the device layer — no second
protocol/vendor integration — see docs/features/042_Device_Control.md's
own "Architecture decision".

Registered via `HomeAssistantPlugin.register_intents()` (see plugin.py),
the new optional `Plugin.register_intents()` hook 042 added to
app/core/plugins.py — see docs/architecture/05_PLUGIN_SDK.md's
"Learnings from 042_Device_Control" for why that hook exists and why a
plain `on_startup()` couldn't do this (no `app` reference, so no way to
reach `app.state.intent_router_service`, `SettingsService`, or
`SecretsService` from inside it).

Rule/keyword-based matching, not NLU — deliberately narrow, same "small,
explicit, revisit once real usage reveals a need" discipline
app/domain/intent.py's own module docstring and
app/services/builtin_intents.py's search-trigger comment already
established for this app's intent router as a whole.
"""

import re
from collections.abc import Callable
from contextlib import AbstractContextManager

from sqlalchemy.orm import Session

from app.domain.intent import IntentHandler, normalize_text
from app.domain.secrets import Encryptor
from app.repositories.secrets_repository import SecretsRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.secrets_service import SecretsService, SecretsUnavailable
from app.services.settings_service import SettingsService

from .domain import HAEntity
from .router import HOMEASSISTANT_TOKEN_SECRET_NAME
from .service import HomeAssistantService, HomeAssistantUnavailable

_TOGGLEABLE_DOMAINS = {"light", "switch"}

# Deliberately narrow phrasing, same reasoning as builtin_intents.py's own
# _SHOPPING_LIST_ADD_RE: one shape per action ("turn on/off X"), not an
# attempt to cover every synonym ("switch on", "power up", ...).
_TURN_ON_RE = re.compile(r"turn on (?:the |my )?(.+)")
_TURN_OFF_RE = re.compile(r"turn off (?:the |my )?(.+)")

# A small, explicit set of phrasings that mean "every light", not one
# named device — checked before falling back to per-entity name
# matching, so "turn off the lights" doesn't fail with "I couldn't find
# a device called 'lights'".
_ALL_LIGHTS_PHRASES = {"lights", "the lights", "all lights", "all the lights"}


def _extract_device_name(text: str, pattern: re.Pattern[str]) -> str:
    match = pattern.search(normalize_text(text))
    return match.group(1).strip() if match else ""


def _find_entity(entities: list[HAEntity], device_name: str) -> HAEntity | None:
    """Matches by friendly_name (case-insensitive, either side containing
    the other) among light/switch entities only — the same rule-based,
    non-fuzzy matching discipline as the rest of this app's intent
    router, not an NLU/embedding-based lookup."""
    normalized_name = normalize_text(device_name)
    for entity in entities:
        if entity.domain not in _TOGGLEABLE_DOMAINS:
            continue
        label = normalize_text(entity.friendly_name or entity.entity_id)
        if normalized_name == label or normalized_name in label or label in normalized_name:
            return entity
    return None


def _resolve_config(
    make_db_session: Callable[[], AbstractContextManager[Session]],
    get_secret_encryptor: Callable[[], Encryptor | None],
) -> tuple[str | None, str | None]:
    """The non-HTTP counterpart to router.py's own per-request Setting/
    Secret resolution — same two values, resolved fresh per call, just
    via a DB session this module opens and closes itself instead of
    FastAPI's `Depends`."""
    with make_db_session() as db:
        settings_service = SettingsService(SettingsRepository(db))
        base_url = settings_service.get_effective_settings().homeassistant_base_url
        secrets_service = SecretsService(SecretsRepository(db), get_secret_encryptor())
        try:
            token = secrets_service.get_secret(HOMEASSISTANT_TOKEN_SECRET_NAME)
        except SecretsUnavailable:
            token = None
    return base_url, token


def _handle_turn(
    text: str,
    pattern: re.Pattern[str],
    home_assistant_service_name: str,
    *,
    get_service: Callable[[], HomeAssistantService],
    make_db_session: Callable[[], AbstractContextManager[Session]],
    get_secret_encryptor: Callable[[], Encryptor | None],
) -> str:
    turning_on = home_assistant_service_name == "turn_on"
    device_name = _extract_device_name(text, pattern)
    if not device_name:
        return f"Which device do you want to turn {'on' if turning_on else 'off'}?"

    service = get_service()
    base_url, token = _resolve_config(make_db_session, get_secret_encryptor)

    if normalize_text(device_name) in _ALL_LIGHTS_PHRASES:
        try:
            service.call_service(
                base_url,
                token,
                domain="light",
                service=home_assistant_service_name,
                entity_id=None,
                data=None,
            )
        except HomeAssistantUnavailable as exc:
            return str(exc)
        return f"Turned {'on' if turning_on else 'off'} all the lights."

    try:
        entities = service.list_entities(base_url, token)
    except HomeAssistantUnavailable as exc:
        return str(exc)

    entity = _find_entity(entities, device_name)
    if entity is None:
        return f"I couldn't find a device called '{device_name}'."

    try:
        service.call_service(
            base_url,
            token,
            domain=entity.domain,
            service=home_assistant_service_name,
            entity_id=entity.entity_id,
            data=None,
        )
    except HomeAssistantUnavailable as exc:
        return str(exc)

    label = entity.friendly_name or entity.entity_id
    return f"Turned {'on' if turning_on else 'off'} {label}."


def register_home_assistant_intents(
    register_intent: Callable[[IntentHandler], None],
    *,
    get_service: Callable[[], HomeAssistantService],
    make_db_session: Callable[[], AbstractContextManager[Session]],
    get_secret_encryptor: Callable[[], Encryptor | None],
) -> None:
    """`get_service` is a callable, not a bound `HomeAssistantService`
    instance — resolved fresh every time a handler actually fires, not
    once at registration time. plugin.py's own `_service` is a
    module-level singleton in router.py that tests swap out (see
    router.py's own docstring); capturing it by value here at
    registration time would silently keep using whatever instance
    existed the moment `register_home_assistant_intents` ran, even after
    a test (or a future re-configuration) replaced it — the same
    "resolve fresh via app.state at call time" discipline
    app/main.py's own `_make_search_service_resolver` already
    established, applied to a plugin-owned singleton instead."""
    register_intent(
        IntentHandler(
            name="home_assistant_turn_on",
            matcher=lambda text: _TURN_ON_RE.search(normalize_text(text)) is not None,
            handle=lambda text: _handle_turn(
                text,
                _TURN_ON_RE,
                "turn_on",
                get_service=get_service,
                make_db_session=make_db_session,
                get_secret_encryptor=get_secret_encryptor,
            ),
        )
    )
    register_intent(
        IntentHandler(
            name="home_assistant_turn_off",
            matcher=lambda text: _TURN_OFF_RE.search(normalize_text(text)) is not None,
            handle=lambda text: _handle_turn(
                text,
                _TURN_OFF_RE,
                "turn_off",
                get_service=get_service,
                make_db_session=make_db_session,
                get_secret_encryptor=get_secret_encryptor,
            ),
        )
    )
