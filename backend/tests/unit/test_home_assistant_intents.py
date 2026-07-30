"""Unit tests for the Home Assistant plugin's voice/intent-router
integration (042_Device_Control). `register_home_assistant_intents` and
`_resolve_config` are exercised against a real, isolated in-memory DB
session (via the `db_session` fixture — same "real Settings/Secrets
services, no HTTP layer" approach test_settings_service.py already
uses) and a fake `HomeAssistantProvider`, never a real network call or a
real FastAPI app.
"""

from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.core.plugins import import_plugin_submodule
from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.repositories.secrets_repository import SecretsRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.secrets_service import SecretsService
from app.services.settings_service import SettingsService

_PLUGIN_DIR = Path(__file__).parents[2].parent / "plugins" / "home-assistant"
_domain = import_plugin_submodule(_PLUGIN_DIR, "domain")
_service_module = import_plugin_submodule(_PLUGIN_DIR, "service")
_router_module = import_plugin_submodule(_PLUGIN_DIR, "router")
_intents_module = import_plugin_submodule(_PLUGIN_DIR, "intents")

HAEntity = _domain.HAEntity
HomeAssistantService = _service_module.HomeAssistantService
HOMEASSISTANT_TOKEN_SECRET_NAME = _router_module.HOMEASSISTANT_TOKEN_SECRET_NAME
register_home_assistant_intents = _intents_module.register_home_assistant_intents

_NOW = datetime(2026, 1, 1, tzinfo=UTC)

_KITCHEN_LIGHT = HAEntity(
    entity_id="light.kitchen",
    domain="light",
    friendly_name="Kitchen Light",
    state="off",
    last_changed=_NOW,
)
_LIVING_ROOM_LIGHT = HAEntity(
    entity_id="light.living_room",
    domain="light",
    friendly_name="Living Room Light",
    state="off",
    last_changed=_NOW,
)
_FAN_SWITCH = HAEntity(
    entity_id="switch.fan",
    domain="switch",
    friendly_name="Fan",
    state="on",
    last_changed=_NOW,
)
_TEMPERATURE_SENSOR = HAEntity(
    entity_id="sensor.temperature",
    domain="sensor",
    friendly_name="Temperature",
    state="21.5",
    last_changed=_NOW,
)


class _FakeProvider:
    def __init__(self, entities: list[Any] | None = None) -> None:
        self.entities = entities if entities is not None else []
        self.call_service_calls: list[dict[str, Any]] = []

    def get_states(self, *, base_url: str, token: str) -> list[Any]:
        return self.entities

    def call_service(
        self,
        *,
        base_url: str,
        token: str,
        domain: str,
        service: str,
        entity_id: str | None,
        data: dict[str, Any] | None,
    ) -> None:
        self.call_service_calls.append(
            {"domain": domain, "service": service, "entity_id": entity_id}
        )


def _make_resolvers(
    db_session: Session, *, encryptor: FernetEncryptor | None
) -> tuple[Any, Any]:
    def make_db_session() -> Any:
        return nullcontext(db_session)

    def get_secret_encryptor() -> FernetEncryptor | None:
        return encryptor

    return make_db_session, get_secret_encryptor


def _register(
    provider: _FakeProvider,
    db_session: Session,
    *,
    encryptor: FernetEncryptor | None,
    max_entities: int = 100,
) -> tuple[Any, Any]:
    """Returns (turn_on_handler, turn_off_handler)."""
    service = HomeAssistantService(provider, max_entities=max_entities)
    make_db_session, get_secret_encryptor = _make_resolvers(db_session, encryptor=encryptor)

    registered: list[Any] = []
    register_home_assistant_intents(
        registered.append,
        get_service=lambda: service,
        make_db_session=make_db_session,
        get_secret_encryptor=get_secret_encryptor,
    )
    by_name = {handler.name: handler for handler in registered}
    return by_name["home_assistant_turn_on"], by_name["home_assistant_turn_off"]


class TestMatching:
    def test_turn_on_matches_a_leading_utterance(self, db_session: Session) -> None:
        turn_on, _turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert turn_on.matcher("turn on the kitchen light") is True

    def test_turn_on_matches_with_a_wake_word_prefix(self, db_session: Session) -> None:
        turn_on, _turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert turn_on.matcher("hey chintu turn on the kitchen light") is True

    def test_turn_off_does_not_match_a_turn_on_utterance(self, db_session: Session) -> None:
        _turn_on, turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert turn_off.matcher("turn on the kitchen light") is False

    def test_unrelated_utterance_matches_neither(self, db_session: Session) -> None:
        turn_on, turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert turn_on.matcher("what time is it") is False
        assert turn_off.matcher("what time is it") is False


class TestUnconfigured:
    def test_turn_on_reports_unconfigured_when_no_base_url(self, db_session: Session) -> None:
        turn_on, _turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert "isn't configured" in turn_on.handle("turn on the kitchen light")

    def test_turn_on_reports_unconfigured_when_no_token(self, db_session: Session) -> None:
        SettingsService(SettingsRepository(db_session)).update_homeassistant_base_url(
            "http://ha.local:8123"
        )
        turn_on, _turn_off = _register(_FakeProvider(), db_session, encryptor=None)
        assert "isn't configured" in turn_on.handle("turn on the kitchen light")


class TestSingleEntity:
    def _configured_db(self, db_session: Session) -> FernetEncryptor:
        SettingsService(SettingsRepository(db_session)).update_homeassistant_base_url(
            "http://ha.local:8123"
        )
        encryptor = FernetEncryptor(Fernet.generate_key().decode("utf-8"))
        SecretsService(SecretsRepository(db_session), encryptor).set_secret(
            HOMEASSISTANT_TOKEN_SECRET_NAME, "secret-token"
        )
        return encryptor

    def test_turn_on_calls_the_service_for_the_matched_entity(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT, _LIVING_ROOM_LIGHT, _FAN_SWITCH])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the kitchen light")

        assert response == "Turned on Kitchen Light."
        assert provider.call_service_calls == [
            {"domain": "light", "service": "turn_on", "entity_id": "light.kitchen"}
        ]

    def test_turn_off_calls_the_service_for_a_switch(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT, _FAN_SWITCH])
        _turn_on, turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_off.handle("turn off the fan")

        assert response == "Turned off Fan."
        assert provider.call_service_calls == [
            {"domain": "switch", "service": "turn_off", "entity_id": "switch.fan"}
        ]

    def test_matches_by_partial_name(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the kitchen")

        assert response == "Turned on Kitchen Light."

    def test_does_not_match_a_sensor_entity(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_TEMPERATURE_SENSOR])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the temperature")

        assert "couldn't find" in response
        assert provider.call_service_calls == []

    def test_unknown_device_name_reports_not_found(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the garage door")

        assert response == "I couldn't find a device called 'garage door'."
        assert provider.call_service_calls == []

    def test_missing_device_name_asks_which_device(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on")

        assert response == "Which device do you want to turn on?"
        assert provider.call_service_calls == []


class TestAllLights:
    def _configured_db(self, db_session: Session) -> FernetEncryptor:
        SettingsService(SettingsRepository(db_session)).update_homeassistant_base_url(
            "http://ha.local:8123"
        )
        encryptor = FernetEncryptor(Fernet.generate_key().decode("utf-8"))
        SecretsService(SecretsRepository(db_session), encryptor).set_secret(
            HOMEASSISTANT_TOKEN_SECRET_NAME, "secret-token"
        )
        return encryptor

    @pytest.mark.parametrize(
        "phrase", ["turn off the lights", "turn off lights", "turn off all the lights"]
    )
    def test_turn_off_the_lights_calls_the_domain_wide_service(
        self, db_session: Session, phrase: str
    ) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT, _LIVING_ROOM_LIGHT])
        _turn_on, turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_off.handle(phrase)

        assert response == "Turned off all the lights."
        assert provider.call_service_calls == [
            {"domain": "light", "service": "turn_off", "entity_id": None}
        ]

    def test_turn_on_the_lights_calls_the_domain_wide_service(self, db_session: Session) -> None:
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the lights")

        assert response == "Turned on all the lights."
        assert provider.call_service_calls == [
            {"domain": "light", "service": "turn_on", "entity_id": None}
        ]

    def test_does_not_shadow_a_specifically_named_light(self, db_session: Session) -> None:
        # "the kitchen light" must still resolve to one entity, not the
        # domain-wide shortcut — only the exact "(all (the)) lights"
        # phrasings trigger the bulk path.
        encryptor = self._configured_db(db_session)
        provider = _FakeProvider([_KITCHEN_LIGHT])
        turn_on, _turn_off = _register(provider, db_session, encryptor=encryptor)

        response = turn_on.handle("turn on the kitchen light")

        assert response == "Turned on Kitchen Light."
        assert provider.call_service_calls == [
            {"domain": "light", "service": "turn_on", "entity_id": "light.kitchen"}
        ]
