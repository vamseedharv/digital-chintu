"""Unit tests for the Home Assistant plugin's service layer
(041_Home_Assistant) — exercised against a fake `HomeAssistantProvider`,
never a real network call. Mirrors this app's usual service-layer test
pattern (fake the Protocol dependency, assert on the wrapping
`*Unavailable` exception), same as backend/tests/unit/test_weather_service.py.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.core.plugins import import_plugin_submodule

_PLUGIN_DIR = Path(__file__).parents[2].parent / "plugins" / "home-assistant"
_domain = import_plugin_submodule(_PLUGIN_DIR, "domain")
_service_module = import_plugin_submodule(_PLUGIN_DIR, "service")

HAEntity = _domain.HAEntity
HomeAssistantProviderError = _domain.HomeAssistantProviderError
HomeAssistantService = _service_module.HomeAssistantService
HomeAssistantUnavailable = _service_module.HomeAssistantUnavailable

_NOW = datetime(2026, 1, 1, tzinfo=UTC)


class _FakeProvider:
    def __init__(
        self,
        *,
        entities: list[Any] | None = None,
        get_states_error: Exception | None = None,
        call_service_error: Exception | None = None,
    ) -> None:
        self.entities = entities if entities is not None else []
        self.get_states_error = get_states_error
        self.call_service_error = call_service_error
        self.get_states_calls: list[dict[str, str]] = []
        self.call_service_calls: list[dict[str, Any]] = []

    def get_states(self, *, base_url: str, token: str) -> list[Any]:
        self.get_states_calls.append({"base_url": base_url, "token": token})
        if self.get_states_error is not None:
            raise self.get_states_error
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
            {
                "base_url": base_url,
                "token": token,
                "domain": domain,
                "service": service,
                "entity_id": entity_id,
                "data": data,
            }
        )
        if self.call_service_error is not None:
            raise self.call_service_error


def _entity(entity_id: str, domain: str) -> Any:
    return HAEntity(
        entity_id=entity_id, domain=domain, friendly_name=None, state="on", last_changed=_NOW
    )


class TestListEntities:
    def test_raises_unavailable_when_base_url_is_missing(self) -> None:
        service = HomeAssistantService(_FakeProvider(), max_entities=100)

        with pytest.raises(HomeAssistantUnavailable, match="instance URL"):
            service.list_entities(None, "some-token")

    def test_raises_unavailable_when_token_is_missing(self) -> None:
        service = HomeAssistantService(_FakeProvider(), max_entities=100)

        with pytest.raises(HomeAssistantUnavailable, match="access token"):
            service.list_entities("http://ha.local:8123", None)

    def test_raises_unavailable_when_base_url_is_empty_string(self) -> None:
        service = HomeAssistantService(_FakeProvider(), max_entities=100)

        with pytest.raises(HomeAssistantUnavailable, match="instance URL"):
            service.list_entities("", "some-token")

    def test_returns_entities_from_the_provider(self) -> None:
        entities = [_entity("light.kitchen", "light"), _entity("sensor.temp", "sensor")]
        provider = _FakeProvider(entities=entities)
        service = HomeAssistantService(provider, max_entities=100)

        result = service.list_entities("http://ha.local:8123", "token")

        assert result == entities
        assert provider.get_states_calls == [
            {"base_url": "http://ha.local:8123", "token": "token"}
        ]

    def test_filters_by_domain(self) -> None:
        entities = [_entity("light.kitchen", "light"), _entity("sensor.temp", "sensor")]
        service = HomeAssistantService(_FakeProvider(entities=entities), max_entities=100)

        result = service.list_entities("http://ha.local:8123", "token", domain="light")

        assert [e.entity_id for e in result] == ["light.kitchen"]

    def test_truncates_to_max_entities(self) -> None:
        entities = [_entity(f"light.l{i}", "light") for i in range(5)]
        service = HomeAssistantService(_FakeProvider(entities=entities), max_entities=2)

        result = service.list_entities("http://ha.local:8123", "token")

        assert len(result) == 2

    def test_wraps_a_provider_error_as_unavailable(self) -> None:
        provider = _FakeProvider(get_states_error=HomeAssistantProviderError("boom"))
        service = HomeAssistantService(provider, max_entities=100)

        with pytest.raises(HomeAssistantUnavailable, match="provider failed"):
            service.list_entities("http://ha.local:8123", "token")


class TestCallService:
    def test_raises_unavailable_when_not_configured(self) -> None:
        service = HomeAssistantService(_FakeProvider(), max_entities=100)

        with pytest.raises(HomeAssistantUnavailable):
            service.call_service(
                None, None, domain="light", service="turn_on", entity_id="light.kitchen", data=None
            )

    def test_delegates_to_the_provider_with_all_arguments(self) -> None:
        provider = _FakeProvider()
        service = HomeAssistantService(provider, max_entities=100)

        service.call_service(
            "http://ha.local:8123",
            "token",
            domain="light",
            service="turn_on",
            entity_id="light.kitchen",
            data={"brightness": 128},
        )

        assert provider.call_service_calls == [
            {
                "base_url": "http://ha.local:8123",
                "token": "token",
                "domain": "light",
                "service": "turn_on",
                "entity_id": "light.kitchen",
                "data": {"brightness": 128},
            }
        ]

    def test_wraps_a_provider_error_as_unavailable(self) -> None:
        provider = _FakeProvider(call_service_error=HomeAssistantProviderError("boom"))
        service = HomeAssistantService(provider, max_entities=100)

        with pytest.raises(HomeAssistantUnavailable, match="provider failed"):
            service.call_service(
                "http://ha.local:8123",
                "token",
                domain="light",
                service="turn_on",
                entity_id="light.kitchen",
                data=None,
            )
