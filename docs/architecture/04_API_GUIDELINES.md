# 04 API Guidelines

Status: **eight endpoint modules implemented** (`health`, `config`, `plugins`,
`settings`, `wake_word`, `stt`, `tts`, `conversation`) — conventions below are
what they follow; apply the same conventions as new endpoints are added.
`conversation` (`014_Conversation_UI`) is also the first to add a WebSocket
route — see the WebSocket section below, which is no longer aspirational.

## REST

- All routes are mounted under a versioned prefix, `/api/v1` (configurable via
  `API_V1_PREFIX`, but there's no reason to change it — it exists so a future
  `/api/v2` can be introduced without breaking `/v1` clients).
- Endpoint modules live in `backend/app/api/v1/endpoints/`, one file per
  resource, aggregated by `backend/app/api/v1/router.py`. Shared FastAPI
  dependency providers (things multiple endpoint modules inject via
  `Depends(...)`) live in `backend/app/api/v1/deps.py` — e.g.
  `get_settings_service`, used by `settings.py` and now also `health.py`/
  `config.py` so all three resolve the same effective values.
- Responses are plain JSON with `snake_case` keys (matches Python/Pydantic
  convention; see `docs/architecture/02_REPOSITORY_STRUCTURE.md` for the
  naming-consistency note about the frontend consuming this as-is).
- The health endpoint (`GET /api/v1/health`) returns a bare `dict[str, str]`
  rather than a Pydantic `response_model` — fine for an endpoint with no real
  schema to document. Every other endpoint has a real `response_model`
  (`RuntimeConfigResponse`, `PluginInfo`, `SettingsResponse`), so FastAPI's
  generated OpenAPI schema (`/openapi.json`) documents them accurately.
- Writes use `PATCH` with a partial-update body (`SettingsUpdate` — every
  field optional, omitted means "don't change this"), not `PUT`: `008_Settings`
  is the first endpoint that writes anything, and a partial update is the
  right shape for "change just the theme, leave the name alone." Validation
  failures return FastAPI's standard `422` and persist nothing.
- CORS is restrictive by default (`CORS_ORIGINS`, comma-separated allow-list
  — no wildcard), configured in `backend/app/main.py`.

## WebSocket

Implemented for the first time by `014_Conversation_UI` —
`GET /api/v1/conversation/ws`, registered in the same
`backend/app/api/v1/endpoints/` module (`conversation.py`) as that
feature's REST introspection endpoint, exactly as this doc previously said
a WS route should be: alongside the REST routes under `api/v1/`, not a
separate top-level concern. FastAPI's native `@router.websocket(...)` is
used directly — no additional library.

Conventions established, to carry forward for the next WS feature:

- **Read-only server push, no client -> server protocol.** The socket only
  ever broadcasts state; any *action* a client can take is a normal REST
  call instead — `014` reuses `POST /api/v1/wake-word/trigger` for the
  server's own mic, and adds `POST /api/v1/conversation/listen` for a
  browser-captured upload (see `docs/features/014_Conversation_UI.md`).
  This keeps the WS handler itself
  trivial (`accept()`, register, loop on `receive_text()` purely to detect
  disconnect, unregister in `finally`) and avoids a second control-plane
  duplicating what REST already does well.
- **A small hub class owns the fan-out**, not the endpoint function itself:
  `ConversationHub` (`backend/app/core/voice/conversation_hub.py`) tracks
  connected sockets in a `set` and exposes `register()`/`unregister()`/a
  broadcast method, structurally typed against a minimal `Protocol`
  (`send_json`) rather than FastAPI's concrete `WebSocket` class — this is
  what let it be unit-tested with a small fake, no real socket needed (see
  `backend/tests/unit/test_conversation_hub.py`).
  `app/api/v1/endpoints/conversation.py`'s WS function is a thin adapter:
  accept, hand the real socket to the hub, loop, unregister.
  Constructed once in `create_app()` (no DB access — safe at that point,
  same reasoning as `WakeWordRuntime`/`SttRuntime`/`TtsRuntime`), started/
  stopped in `lifespan()` alongside them.
- **Messages are plain JSON text frames** (`{"type": "...", ...}`), no
  binary frames — audio itself is fetched separately over REST
  (`POST /api/v1/tts/speak`), not streamed over the socket, to avoid
  base64 bloat and binary-frame handling on both ends.
- **Testing**: Starlette's `TestClient.websocket_connect()` (no extra
  dependency) drives real integration tests against the real app —
  publish an event onto the real event bus the hub subscribes to, then
  assert on the exact messages received over a real (test) socket
  connection (`backend/tests/integration/test_conversation_api.py`).

## Versioning

Only `v1` exists. Breaking changes to a shipped endpoint should go in a new
`v2` module rather than mutating `v1` in place, once there are real clients
depending on it (not a concern yet, at this stage).
