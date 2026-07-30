"""Domain-level concepts for the Home Assistant plugin (041_Home_Assistant)
— framework-independent, no httpx/Pydantic coupling, mirroring the
domain/provider split every core integration in this app already uses
(e.g. backend/app/domain/weather.py). Lives inside the plugin package
rather than backend/app/domain/ — a plugin has equivalent trust to core
code (see docs/architecture/05_PLUGIN_SDK.md's "Trust model") but no
persistence/domain-module extension point of its own, so this file is
the plugin's *own* copy of that same layering discipline, not a
core-owned module.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class HAEntity:
    """One entity's current state, as reported by `GET /api/states`.
    `domain` is derived from `entity_id`'s prefix (e.g. `"light"` from
    `"light.kitchen"`) — Home Assistant's own convention, not a separate
    field in its API response."""

    entity_id: str
    domain: str
    friendly_name: str | None
    state: str
    last_changed: datetime


class HomeAssistantProviderError(Exception):
    """Raised by a `HomeAssistantProvider` implementation when a request
    fails (network error, bad response, invalid token, unknown
    entity/service, malformed payload). Caught by this package's own
    service.py, never expected to escape it."""


class HomeAssistantProvider(Protocol):
    """A pluggable Home Assistant backend — the interface service.py
    depends on, so tests can inject a fake instead of hitting a real
    instance. The only real implementation is provider.py's
    `HomeAssistantApiProvider`."""

    def get_states(self, *, base_url: str, token: str) -> list[HAEntity]: ...

    def call_service(
        self,
        *,
        base_url: str,
        token: str,
        domain: str,
        service: str,
        entity_id: str | None,
        data: dict[str, Any] | None,
    ) -> None: ...
