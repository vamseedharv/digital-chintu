# 04 API Guidelines

Status: dozens of endpoint modules implemented since this doc's original
"eleven modules" snapshot — conventions below are what they follow; apply
the same conventions as new endpoints are added, and see each feature's own
doc for anything module-specific. `search.py` (`034_Search`) follows
`wake_word.py`/`stt.py`/`tts.py`'s own status+action split
(`GET /search/status` reports configuration without a live probe;
`POST /search` does the real work, `503` on failure — the same
`TtsUnavailable`-style single-exception-to-`503` pattern `tts.py`'s
`POST /speak` already established). `038_Mobile_API` is the first feature
to review this whole surface specifically for a second (mobile) client's
needs — see "Mobile-oriented conventions" below.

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
  `038_Mobile_API` revisited and confirmed this choice — see that doc's
  "Casing/client-generation decision" and "Mobile-oriented conventions"
  below.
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

First implemented by `014_Conversation_UI`: `GET /api/v1/ws/conversation`
(`backend/app/api/v1/endpoints/conversation.py`), registered alongside the
REST routes under `api/v1/router.py` exactly as this doc previously
recommended sight-unseen — not a separate top-level concern. Server ->
client: a `status` snapshot on connect, then `listening_started`/
`transcript` events, unconditionally, same as always. Client -> server:
optional, as of `052_Cloud_Voice_Endpoints` (`052e`/`052f`) — see
"Bidirectional capability negotiation" below; a connection that sends
nothing still gets exactly the original receive-only behavior. FastAPI's
generated OpenAPI schema does not document WebSocket routes —
`/openapi.json` has no entry for this endpoint, which is expected, not a
gap.

`029_Notifications` added the app's second: `GET /api/v1/ws/notifications`
(`backend/app/api/v1/endpoints/notifications.py`), same conventions —
registered alongside its own REST routes, server -> client only (a
`notification` message per newly recorded notification), no client ->
server messages, no OpenAPI entry.

### Bidirectional capability negotiation (`052_Cloud_Voice_Endpoints`)

`/ws/notifications` stays receive-only from the client's perspective —
nothing in this epic touches it. `/ws/conversation` gained one optional
inbound message type in `052e`/`052f`: a per-connection
`VoiceSessionManager` (`backend/app/core/voice/session_manager.py`)
handles a `capability_report` and replies with `session_config`, per the
contract below — designed in `052b`, wired up for real in `052e` (server:
`app/api/v1/endpoints/conversation.py`) and `052f` (client:
`frontend-dashboard/src/voice/voiceSessionClient.ts`, sent from
`useConversation.ts`'s own `socket.onopen`). A connection that never
sends this — every client before `052f`, and `/ws/notifications` always —
gets exactly the original receive-only behavior.

**Known limitation, stated plainly**: this negotiates and reports
`session_config.mode` accurately (including real `"private"` grants, see
`052e` below), but no separate private-audio-delivery channel exists
yet — every session's actual wake-word/transcript traffic still flows
through the pre-existing global broadcast (`ConversationRuntime`)
regardless of negotiated mode. Building real per-session audio routing
needs message types beyond what's documented here — tracked as a
follow-up in `BACKLOG.md`, not silently unimplemented. See
`VoiceSessionManager`'s own module docstring for the full reasoning.

Message envelope (both directions): `{"v": 1, "type": "<message_type>", ...}`
— a `v` field from message one, so a future breaking change can be
version-gated rather than silently misinterpreted by an older client/server.

**Client -> server, sent once immediately after connecting in
capability-negotiation mode** (a connection that never sends this gets
exactly today's behavior — see the Migration Strategy section of
`052_Cloud_Voice_Endpoints.md`):

```json
{
  "v": 1,
  "type": "capability_report",
  "audio_worklet": true,
  "wasm_simd": true,
  "shared_array_buffer": false,
  "media_recorder": true,
  "opus": true,
  "wants_private": true
}
```

- `shared_array_buffer` is expected `false` on most Android TV browsers
  today (see `052_Cloud_Voice_Endpoints.md`'s Risk Assessment) — the server
  never requires it; client-side ONNX inference already runs
  single-threaded WASM regardless (see `051_Browser_Wake_Word`'s own
  `wakeWordPipeline.ts`), so this field is informational, not a hard
  requirement gate.
- `wants_private` is the client's request for a non-broadcast session (see
  Design Decision 1 in `052_Cloud_Voice_Endpoints.md`) — the server may
  still refuse (e.g. no authenticated user session present) via
  `session_config.mode`. `052f`'s own client always sends `false` today —
  no UI anywhere lets a user opt into a private session yet, so this
  field exists on the wire and is honestly negotiated, but nothing
  currently requests `true` in practice.

**Server -> client, sent once in reply**:

```json
{
  "v": 1,
  "type": "session_config",
  "mode": "broadcast",
  "stt_provider": "whisper_cpp",
  "audio_format": {"sample_rate_hz": 16000, "encoding": "pcm16"}
}
```

- `mode` is `"broadcast"` (today's global `ConversationRuntime` behavior,
  still the unconditional default) or `"private"` (requires
  `wants_private: true` **and** a valid `UserAuthService` session on the
  connection — resolved during the WS handshake by
  `app/api/v1/deps.py`'s `get_current_websocket_user`, `052e` — falls
  back to `"broadcast"` otherwise, never errors the connection closed
  just because private mode wasn't grantable). See this section's own
  "Known limitation" note above for what `"private"` does and doesn't
  change today.
- `stt_provider` names whichever `SpeechProvider` (see
  `backend/app/core/voice/stt_engine.py`) the server is actually configured
  with — `"whisper_cpp"` today, a cloud provider's own name once `052a`'s
  Protocol boundary gets a second real implementation (out of this epic's
  own scope — see its Non-goals).
- `audio_format` is fixed at `{16000, "pcm16"}` for the whole of this epic
  — matches `051_Browser_Wake_Word`'s existing capture format exactly, no
  new client-side encoding work implied.

No OpenAPI entry (same reasoning as the two existing WS routes above).

## Mobile-oriented conventions (`038_Mobile_API`)

The first feature to review this whole REST/WebSocket surface specifically
for a second, non-browser client's needs, rather than extending it feature-
by-feature without that lens. Extended existing infrastructure rather than
forking a parallel mobile-specific API — see
`docs/features/038_Mobile_API.md` for the full review and its "Scope
decision" on what stayed out (real push delivery, pagination on the small
household-scale list endpoints).

- **Auth/session model**: `048_Admin_Panel`'s `AdminAuthService` session
  (the only auth anywhere in this app) now accepts a session id from either
  the browser's `HttpOnly` cookie *or* an `Authorization: Bearer <token>`
  header — a native mobile client can't rely on cookie-jar persistence the
  way a browser does, so `POST /admin/auth/login` now also returns the raw
  session id in its JSON body for a client to store itself (e.g. in a
  platform keychain). One underlying session, two transports — not two
  auth systems. See `app/api/v1/deps.py`'s `require_admin_session`/
  `extract_bearer_token`.
- **Push-notification hook point**: `POST`/`DELETE /api/v1/notifications/devices`
  — a device-token registry a future push-delivery feature would read from
  (via the same `NotificationSink` Protocol `017_Reminders` already
  defined). No actual push sending exists yet — this is a registry only,
  the same "define the interface, ship an honest stub" discipline `017`
  used for `LoggingNotificationSink`.
- **Payload size for constrained connections**: `GZipMiddleware`
  (`app/main.py`, `minimum_size=500`) transparently compresses every
  response above the threshold — every existing client already sends
  `Accept-Encoding: gzip` and decodes it automatically, so this needed no
  client-side change anywhere, dashboard included.
- Every other REST/WebSocket convention above and below is unchanged —
  `038` extended, it did not fork.

## Observability (`043_Logging`)

Closes the "Request-logging middleware" gap `004 Backend Core` had carried
since Project Setup (`core/logging.py` configured the logger itself, but
nothing logged each request/response automatically) — see
`docs/features/043_Logging.md` for the full design.

- **`X-Request-ID` response header**: every HTTP response carries a
  server-generated request id (`app/core/request_logging.py`'s
  `RequestLoggingMiddleware`), useful for correlating a client-visible
  error with the matching backend log line. Never accepted from an
  incoming request header — generated server-side only, the same
  "don't trust a client-supplied value here" reasoning
  `app/api/v1/endpoints/admin.py`'s own `_client_key` already applies to
  `X-Forwarded-For`.
- **One structured access-log line per request** (method, path, status,
  duration) at `INFO`, plus every other log line emitted while handling
  that request (from any module, any layer) automatically carries the
  same request id — see `app/core/logging.py`'s `_RequestIdFilter`.
- **`GET`/`PATCH /api/v1/admin/logs[/level]`**: an admin-only (see
  `048_Admin_Panel`'s auth gate) view over the current rotating log file
  and its runtime log level — not a general-purpose log-shipping API,
  scoped to "recent activity" only (see the feature doc's own
  "Non-goals").

## Versioning

Only `v1` exists. Breaking changes to a shipped endpoint should go in a new
`v2` module rather than mutating `v1` in place, once there are real clients
depending on it (not a concern yet, at this stage).
