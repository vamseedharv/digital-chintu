"""Home Assistant-backed entity/state/service-call provider
(041_Home_Assistant) — calls a self-hosted Home Assistant instance's REST
API (`GET /api/states`, `POST /api/services/{domain}/{service}`)
authenticated via a long-lived access token
(`Authorization: Bearer <token>`).

**REST only, deliberately** — see docs/features/041_Home_Assistant.md's
"API surface decision" for the full reasoning: every existing external
integration in this app (Weather, Spotify, YouTube, News, Calendar) is
request/response REST, none maintain a persistent connection to the
external service; Home Assistant's REST API alone fully covers
"entities, states, service calls" (its WebSocket API's real advantage —
live push — isn't needed here, since the dashboard already polls on
mount like every other widget). Live push via Home Assistant's
WebSocket API is documented, deliberate future scope, not implemented.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead
of hitting a live instance — the same precedent
backend/app/core/weather/openweathermap_provider.py already set for
itself.
"""

from datetime import datetime
from typing import Any, cast

import httpx

from .domain import HAEntity, HomeAssistantProviderError


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _parse_entity(payload: dict[str, Any]) -> HAEntity:
    entity_id = str(payload["entity_id"])
    domain = entity_id.split(".", 1)[0]
    attributes = payload.get("attributes") or {}
    friendly_name = attributes.get("friendly_name")
    last_changed_raw = str(payload["last_changed"]).replace("Z", "+00:00")
    return HAEntity(
        entity_id=entity_id,
        domain=domain,
        friendly_name=str(friendly_name) if friendly_name is not None else None,
        state=str(payload["state"]),
        last_changed=datetime.fromisoformat(last_changed_raw),
    )


class HomeAssistantApiProvider:
    """Implements `domain.HomeAssistantProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def get_states(self, *, base_url: str, token: str) -> list[HAEntity]:
        payload = self._request("GET", f"{base_url.rstrip('/')}/api/states", token)
        try:
            items = cast(list[dict[str, Any]], payload)
            return [_parse_entity(item) for item in items]
        except (KeyError, TypeError, ValueError) as exc:
            raise HomeAssistantProviderError(
                f"Malformed Home Assistant response: {exc}"
            ) from exc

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
        body: dict[str, Any] = dict(data or {})
        if entity_id is not None:
            body["entity_id"] = entity_id
        self._request(
            "POST",
            f"{base_url.rstrip('/')}/api/services/{domain}/{service}",
            token,
            json_body=body,
        )

    def _request(
        self,
        method: str,
        url: str,
        token: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.request(
                    method, url, headers=_auth_headers(token), json=json_body
                )
                response.raise_for_status()
                if not response.content:
                    return None
                return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HomeAssistantProviderError(f"Home Assistant request failed: {exc}") from exc
