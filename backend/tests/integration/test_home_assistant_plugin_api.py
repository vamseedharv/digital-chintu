"""Integration tests for the Home Assistant plugin's REST surface
(041_Home_Assistant) — mounted at /api/v1/plugins/home-assistant via the
real plugin framework (see app/core/plugins.py), exercised through the
default `client` fixture (tests/conftest.py), whose default PLUGINS_DIR
is the repo-root plugins/ directory — the same one the real deployment
uses. Mirrors test_weather_api.py's pattern: an encryptor must be
installed before a token can be stored, and a module-level fake
provider is swapped in (via `import_plugin_submodule`, reaching the
plugin router's own `_service` singleton — see router.py's own
docstring on why it's module-level, not `app.state`) for the
"configured and reachable" success-path tests.
"""

from datetime import UTC, datetime
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.plugins import import_plugin_submodule
from app.core.secrets.fernet_encryptor import FernetEncryptor

_PLUGIN_DIR = Path(__file__).parents[2].parent / "plugins" / "home-assistant"
_domain = import_plugin_submodule(_PLUGIN_DIR, "domain")
_router_module = import_plugin_submodule(_PLUGIN_DIR, "router")
_service_module = import_plugin_submodule(_PLUGIN_DIR, "service")

HAEntity = _domain.HAEntity
HomeAssistantProviderError = _domain.HomeAssistantProviderError
HomeAssistantService = _service_module.HomeAssistantService

_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_ENTITIES = [
    HAEntity(
        entity_id="light.kitchen",
        domain="light",
        friendly_name="Kitchen Light",
        state="on",
        last_changed=_NOW,
    ),
    HAEntity(
        entity_id="sensor.temperature",
        domain="sensor",
        friendly_name=None,
        state="21.5",
        last_changed=_NOW,
    ),
]


class _FakeProvider:
    def __init__(self, entities: list[object] | None = None, *, raises: bool = False) -> None:
        self._entities = entities if entities is not None else _ENTITIES
        self._raises = raises

    def get_states(self, *, base_url: str, token: str) -> list[object]:
        if self._raises:
            raise HomeAssistantProviderError("boom")
        return self._entities

    def call_service(self, **_kwargs: object) -> None:
        if self._raises:
            raise HomeAssistantProviderError("boom")


def _install_fake_provider(entities: list[object] | None = None, *, raises: bool = False) -> None:
    _router_module._service = HomeAssistantService(  # type: ignore[attr-defined]
        _FakeProvider(entities, raises=raises), max_entities=100
    )


def _install_encryptor(client: TestClient) -> None:
    client.app.state.secret_encryptor = FernetEncryptor(  # type: ignore[attr-defined]
        Fernet.generate_key().decode("utf-8")
    )


def _configure_base_url(client: TestClient, base_url: str = "http://ha.local:8123") -> None:
    response = client.patch("/api/v1/settings", json={"homeassistant_base_url": base_url})
    assert response.status_code == 200


def _configure_token(client: TestClient, token: str = "abc123") -> None:
    response = client.put("/api/v1/plugins/home-assistant/token", json={"token": token})
    assert response.status_code == 200


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/plugins/home-assistant/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_unavailable_when_only_base_url_is_configured(client: TestClient) -> None:
    _configure_base_url(client)

    response = client.get("/api/v1/plugins/home-assistant/status")

    assert response.json() == {"available": False}


def test_status_reports_unavailable_when_only_token_is_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_token(client)

    response = client.get("/api/v1/plugins/home-assistant/status")

    assert response.json() == {"available": False}


def test_status_reports_available_once_both_base_url_and_token_are_configured(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)

    response = client.get("/api/v1/plugins/home-assistant/status")

    assert response.json() == {"available": True}


def test_entities_returns_503_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/plugins/home-assistant/entities")

    assert response.status_code == 503


def test_entities_returns_503_when_token_is_missing(client: TestClient) -> None:
    _configure_base_url(client)

    response = client.get("/api/v1/plugins/home-assistant/entities")

    assert response.status_code == 503


def test_entities_returns_the_configured_providers_entities(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(_ENTITIES)

    response = client.get("/api/v1/plugins/home-assistant/entities")

    assert response.status_code == 200
    body = response.json()
    assert len(body["entities"]) == 2
    assert body["entities"][0]["entity_id"] == "light.kitchen"
    assert body["entities"][0]["friendly_name"] == "Kitchen Light"


def test_entities_can_be_filtered_by_domain(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(_ENTITIES)

    response = client.get("/api/v1/plugins/home-assistant/entities?domain=light")

    body = response.json()
    assert len(body["entities"]) == 1
    assert body["entities"][0]["domain"] == "light"


def test_entities_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(raises=True)

    response = client.get("/api/v1/plugins/home-assistant/entities")

    assert response.status_code == 503


def test_call_service_returns_503_when_nothing_is_configured(client: TestClient) -> None:
    response = client.post(
        "/api/v1/plugins/home-assistant/services/light/turn_on",
        json={"entity_id": "light.kitchen"},
    )

    assert response.status_code == 503


def test_call_service_succeeds_when_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider()

    response = client.post(
        "/api/v1/plugins/home-assistant/services/light/turn_on",
        json={"entity_id": "light.kitchen", "data": {"brightness": 128}},
    )

    assert response.status_code == 204


def test_call_service_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(raises=True)

    response = client.post(
        "/api/v1/plugins/home-assistant/services/light/turn_on",
        json={"entity_id": "light.kitchen"},
    )

    assert response.status_code == 503


def test_set_token_returns_503_when_no_encryption_key_is_configured(client: TestClient) -> None:
    response = client.put("/api/v1/plugins/home-assistant/token", json={"token": "abc123"})

    assert response.status_code == 503


def test_set_token_succeeds_once_encryption_is_configured(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put("/api/v1/plugins/home-assistant/token", json={"token": "abc123"})

    assert response.status_code == 200
    assert response.json() == {"configured": True}


def test_set_token_rejects_a_blank_value(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put("/api/v1/plugins/home-assistant/token", json={"token": "   "})

    assert response.status_code == 422


def test_delete_token_clears_a_configured_token(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_token(client)

    response = client.delete("/api/v1/plugins/home-assistant/token")

    assert response.status_code == 204
    assert client.get("/api/v1/secrets").json() == {"names": []}


def test_delete_token_is_idempotent_when_nothing_was_configured(client: TestClient) -> None:
    response = client.delete("/api/v1/plugins/home-assistant/token")

    assert response.status_code == 204


def test_the_token_is_never_returned_by_any_home_assistant_endpoint(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client, "super-secret-value")
    _install_fake_provider(_ENTITIES)

    status_response = client.get("/api/v1/plugins/home-assistant/status")
    entities_response = client.get("/api/v1/plugins/home-assistant/entities")

    assert "super-secret-value" not in status_response.text
    assert "super-secret-value" not in entities_response.text


def test_openapi_schema_documents_the_home_assistant_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/plugins/home-assistant/status"]
    assert "get" in paths["/api/v1/plugins/home-assistant/entities"]
    assert "post" in paths["/api/v1/plugins/home-assistant/services/{domain}/{service_name}"]
    assert "put" in paths["/api/v1/plugins/home-assistant/token"]
    assert "delete" in paths["/api/v1/plugins/home-assistant/token"]


def test_the_app_starts_and_serves_other_features_with_home_assistant_unconfigured(
    client: TestClient,
) -> None:
    # 041_Home_Assistant's core constraint: the app must work fully without
    # Home Assistant configured — a smoke check that mounting this plugin
    # didn't break anything else.
    response = client.get("/api/v1/health")

    assert response.status_code == 200


# --- device-control voice intents (042_Device_Control) ---------------------


def test_home_assistant_intents_are_registered_on_the_real_app(client: TestClient) -> None:
    response = client.get("/api/v1/intent/status")

    registered = response.json()["registered_intents"]
    assert "home_assistant_turn_on" in registered
    assert "home_assistant_turn_off" in registered


def test_turn_on_intent_reports_unconfigured_when_nothing_is_set_up(client: TestClient) -> None:
    response = client.post(
        "/api/v1/intent/route", json={"text": "turn on the kitchen light"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is True
    assert body["intent"] == "home_assistant_turn_on"
    assert "isn't configured" in body["response"]


def test_turn_on_intent_calls_the_configured_providers_matched_entity(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(_ENTITIES)

    response = client.post(
        "/api/v1/intent/route", json={"text": "turn on the kitchen light"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "home_assistant_turn_on"
    assert body["response"] == "Turned on Kitchen Light."

    # Proves the intent handler used the *swapped* fake provider (set via
    # _install_fake_provider *after* the app — and this plugin's
    # register_intents() — had already been built), not a stale reference
    # captured at plugin-module import time. See plugin.py's own
    # _get_home_assistant_service docstring for why this matters.
    entities_response = client.get("/api/v1/plugins/home-assistant/entities")
    assert entities_response.status_code == 200


def test_turn_off_the_lights_intent_calls_the_domain_wide_service(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(_ENTITIES)

    response = client.post("/api/v1/intent/route", json={"text": "turn off the lights"})

    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "home_assistant_turn_off"
    assert body["response"] == "Turned off all the lights."


def test_turn_on_intent_reports_not_found_for_an_unknown_device(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_base_url(client)
    _configure_token(client)
    _install_fake_provider(_ENTITIES)

    response = client.post(
        "/api/v1/intent/route", json={"text": "turn on the garage door"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "home_assistant_turn_on"
    assert "couldn't find" in body["response"]
