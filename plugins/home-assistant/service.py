"""Business logic for the Home Assistant plugin (041_Home_Assistant):
validates the configured base URL/token are present, delegates to a
pluggable `HomeAssistantProvider`, and turns "not configured" or "the
provider failed" into a single `HomeAssistantUnavailable` a caller (the
REST router) can catch and react to however fits its own context —
mirrors backend/app/services/weather_service.py's `WeatherUnavailable`
shape, including its "base_url/token are per-request, DB/Secret-backed
inputs, not held by this service" split: `homeassistant_base_url` is a
Setting and the token is a Secret, both of which can change between one
call and the next (see router.py).
"""

import logging
from typing import Any

from .domain import HAEntity, HomeAssistantProvider, HomeAssistantProviderError

logger = logging.getLogger(__name__)


class HomeAssistantUnavailable(Exception):
    """No base URL is configured, no token is configured, or the
    configured instance failed to respond. Always fails soft — never
    raised past this module without being deliberately caught by a
    caller."""


class HomeAssistantService:
    def __init__(self, provider: HomeAssistantProvider, *, max_entities: int) -> None:
        self._provider = provider
        self._max_entities = max_entities

    def list_entities(
        self, base_url: str | None, token: str | None, *, domain: str | None = None
    ) -> list[HAEntity]:
        self._require_configured(base_url, token)
        assert base_url is not None and token is not None  # narrowed by _require_configured
        try:
            entities: list[HAEntity] = self._provider.get_states(base_url=base_url, token=token)
        except HomeAssistantProviderError as exc:
            logger.exception("Home Assistant provider failed")
            raise HomeAssistantUnavailable(f"Home Assistant provider failed: {exc}") from exc
        if domain is not None:
            entities = [e for e in entities if e.domain == domain]
        return entities[: self._max_entities]

    def call_service(
        self,
        base_url: str | None,
        token: str | None,
        *,
        domain: str,
        service: str,
        entity_id: str | None,
        data: dict[str, Any] | None,
    ) -> None:
        self._require_configured(base_url, token)
        assert base_url is not None and token is not None  # narrowed by _require_configured
        try:
            self._provider.call_service(
                base_url=base_url,
                token=token,
                domain=domain,
                service=service,
                entity_id=entity_id,
                data=data,
            )
        except HomeAssistantProviderError as exc:
            logger.exception("Home Assistant provider failed")
            raise HomeAssistantUnavailable(f"Home Assistant provider failed: {exc}") from exc

    @staticmethod
    def _require_configured(base_url: str | None, token: str | None) -> None:
        if not base_url:
            raise HomeAssistantUnavailable(
                "Home Assistant isn't configured — add the instance URL in Settings."
            )
        if not token:
            raise HomeAssistantUnavailable(
                "Home Assistant isn't configured — add a long-lived access token in Settings."
            )
