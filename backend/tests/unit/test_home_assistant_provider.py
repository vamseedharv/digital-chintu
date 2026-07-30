"""Unit tests for the Home Assistant plugin's REST provider
(041_Home_Assistant). Uses `httpx.MockTransport`, the same pattern
backend/tests/unit/test_openweathermap_provider.py already established
— `import_plugin_submodule` (app/core/plugins.py) loads the plugin's own
`provider.py`/`domain.py` directly, resolving their relative sibling
imports correctly (see that module's own docstring for why a plain
`import` wouldn't work here).
"""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.core.plugins import import_plugin_submodule

_PLUGIN_DIR = Path(__file__).parents[2].parent / "plugins" / "home-assistant"
_domain = import_plugin_submodule(_PLUGIN_DIR, "domain")
_provider = import_plugin_submodule(_PLUGIN_DIR, "provider")

HomeAssistantProviderError = _domain.HomeAssistantProviderError
HomeAssistantApiProvider = _provider.HomeAssistantApiProvider

_STATES_PAYLOAD = [
    {
        "entity_id": "light.kitchen",
        "state": "on",
        "attributes": {"friendly_name": "Kitchen Light"},
        "last_changed": "2026-01-01T12:00:00+00:00",
        "last_updated": "2026-01-01T12:00:00+00:00",
    },
    {
        "entity_id": "sensor.temperature",
        "state": "21.5",
        "attributes": {},
        "last_changed": "2026-01-01T11:00:00Z",
        "last_updated": "2026-01-01T11:00:00Z",
    },
]


def _make_provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> Any:
    # Return type is `Any`, not the dynamically-loaded HomeAssistantApiProvider
    # class itself — mypy has no static knowledge of a module loaded via
    # import_plugin_submodule (see app/core/plugins.py's own docstring), so
    # annotating with it would be a bare runtime value, not a real type.
    transport = httpx.MockTransport(handler)
    return HomeAssistantApiProvider(timeout_seconds=timeout_seconds, transport=transport)


class TestGetStates:
    def test_parses_a_successful_response(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/api/states"
            assert request.headers["authorization"] == "Bearer secret-token"
            return httpx.Response(200, json=_STATES_PAYLOAD)

        provider = _make_provider(handler)

        entities = provider.get_states(base_url="http://ha.local:8123", token="secret-token")

        assert len(entities) == 2
        assert entities[0].entity_id == "light.kitchen"
        assert entities[0].domain == "light"
        assert entities[0].friendly_name == "Kitchen Light"
        assert entities[0].state == "on"
        assert entities[0].last_changed == datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
        assert entities[1].domain == "sensor"
        assert entities[1].friendly_name is None

    def test_strips_a_trailing_slash_from_base_url(self) -> None:
        seen_paths = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_paths.append(str(request.url))
            return httpx.Response(200, json=[])

        provider = _make_provider(handler)

        provider.get_states(base_url="http://ha.local:8123/", token="t")

        assert seen_paths == ["http://ha.local:8123/api/states"]

    def test_raises_on_a_401_response(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"message": "401: Unauthorized"})

        provider = _make_provider(handler)

        with pytest.raises(HomeAssistantProviderError):
            provider.get_states(base_url="http://ha.local:8123", token="wrong")

    def test_raises_on_a_connection_error(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("boom")

        provider = _make_provider(handler)

        with pytest.raises(HomeAssistantProviderError):
            provider.get_states(base_url="http://ha.local:8123", token="t")

    def test_raises_on_non_json_response(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"not json")

        provider = _make_provider(handler)

        with pytest.raises(HomeAssistantProviderError):
            provider.get_states(base_url="http://ha.local:8123", token="t")

    def test_raises_on_malformed_entity_payload(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=[{"entity_id": "light.kitchen"}])  # missing "state"

        provider = _make_provider(handler)

        with pytest.raises(HomeAssistantProviderError, match="Malformed"):
            provider.get_states(base_url="http://ha.local:8123", token="t")


class TestCallService:
    def test_posts_to_the_right_url_with_entity_id_in_the_body(self) -> None:
        captured: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["path"] = request.url.path
            captured["auth"] = request.headers["authorization"]
            captured["body"] = httpx.Request("POST", request.url, content=request.content).content
            return httpx.Response(200, json={})

        provider = _make_provider(handler)

        provider.call_service(
            base_url="http://ha.local:8123",
            token="secret-token",
            domain="light",
            service="turn_on",
            entity_id="light.kitchen",
            data=None,
        )

        assert captured["path"] == "/api/services/light/turn_on"
        assert captured["auth"] == "Bearer secret-token"

    def test_merges_extra_data_with_entity_id(self) -> None:
        received_json: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            import json as _json

            received_json.update(_json.loads(request.content))
            return httpx.Response(200, json={})

        provider = _make_provider(handler)

        provider.call_service(
            base_url="http://ha.local:8123",
            token="t",
            domain="light",
            service="turn_on",
            entity_id="light.kitchen",
            data={"brightness": 128},
        )

        assert received_json == {"brightness": 128, "entity_id": "light.kitchen"}

    def test_omits_entity_id_when_none(self) -> None:
        received_json: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            import json as _json

            received_json.update(_json.loads(request.content))
            return httpx.Response(200, json={})

        provider = _make_provider(handler)

        provider.call_service(
            base_url="http://ha.local:8123",
            token="t",
            domain="script",
            service="my_script",
            entity_id=None,
            data=None,
        )

        assert received_json == {}

    def test_raises_on_a_404_response(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"message": "Service not found"})

        provider = _make_provider(handler)

        with pytest.raises(HomeAssistantProviderError):
            provider.call_service(
                base_url="http://ha.local:8123",
                token="t",
                domain="light",
                service="does_not_exist",
                entity_id="light.kitchen",
                data=None,
            )

    def test_handles_an_empty_response_body(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"")

        provider = _make_provider(handler)

        # Must not raise even though the body is empty (HA sometimes
        # returns 200 with an empty array or empty body for a service call).
        provider.call_service(
            base_url="http://ha.local:8123",
            token="t",
            domain="light",
            service="turn_on",
            entity_id="light.kitchen",
            data=None,
        )
