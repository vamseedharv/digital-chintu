"""Shared WebSocket connection-registry primitive (`052_Cloud_Voice_Endpoints`,
sub-feature `052c`) — extracted from `ConversationRuntime`
(`app/core/voice/conversation.py`) and `NotificationBroadcaster`
(`app/core/notifications/broadcaster.py`), which each independently defined
their own `ConnectionLike` Protocol, their own `set[ConnectionLike]`, and
their own connect/disconnect/broadcast-with-silent-drop loop — confirmed
structurally identical by `052_Cloud_Voice_Endpoints.md`'s architecture
review. Both now build on this instead of maintaining their own copies; see
each module's own docstring for what stayed the same from their callers'
point of view (nothing — this is a pure internal refactor).

Adds a periodic heartbeat sweep neither predecessor had. Before this, a
connection that died silently (no clean WebSocket close frame — a dropped
wifi link, a killed mobile app, a network black hole) would linger in the
registry, undetected, until the next real broadcast happened to be attempted
against it. For a broadcaster with bursty traffic (`/ws/conversation` only
sends on a wake event; `/ws/notifications` only sends when something is
actually recorded) that could be minutes or longer. `start_heartbeat()`
bounds that to `heartbeat_interval_seconds` by proactively sending a
lightweight `{"type": "heartbeat"}` message to every connection on a timer
and dropping any whose send fails — the same "send it, catch the failure,
disconnect" contract `broadcast()` already uses, so no new failure-handling
concept is introduced. Every existing consumer's frontend message handler
(`useConversation.ts`, `NotificationCenterProvider.tsx`) already ignores
unrecognized `type` values, so this required no client-side change to be
safe to send.

This does not, and cannot, catch every kind of silent network failure — a
`send_json()` call can still block rather than raise immediately, depending
on OS-level socket buffering, so a connection wedged in that state isn't
cleaned up until its underlying transport eventually does error. Real
bidirectional ping/pong with a client-side response deadline would close
that gap further but requires the client to participate in the protocol,
which is out of `052c`'s scope (see `docs/features/052_Cloud_Voice_Endpoints.md`'s
Design Decision 5) — this sweep is a real, useful improvement over today's
"only cleaned up on the next real broadcast" behavior, not a claim of
complete liveness detection."""

import asyncio
import contextlib
import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class ConnectionLike(Protocol):
    """The one method this module needs from a WebSocket connection.
    `starlette.websockets.WebSocket` satisfies this structurally — same
    minimal-Protocol reasoning `ConversationRuntime`/`NotificationBroadcaster`
    each already applied to their own, now-removed, copies of this type."""

    async def send_json(self, data: dict[str, object]) -> None: ...


class ConnectionRegistry[T: ConnectionLike]:
    """Tracks a set of live WebSocket-like connections and fans a message
    out to all of them, silently dropping any connection whose send fails.
    `name` is used only in log messages, to tell one registry's dropped
    connections apart from another's in shared logs."""

    def __init__(self, *, name: str, heartbeat_interval_seconds: float | None = 30.0) -> None:
        self._name = name
        self._connections: set[T] = set()
        self._heartbeat_interval_seconds = heartbeat_interval_seconds
        self._heartbeat_task: asyncio.Task[None] | None = None

    @property
    def connections(self) -> frozenset[T]:
        return frozenset(self._connections)

    def connect(self, connection: T) -> None:
        self._connections.add(connection)

    def disconnect(self, connection: T) -> None:
        self._connections.discard(connection)

    def clear(self) -> None:
        self._connections.clear()

    async def broadcast(self, data: dict[str, object]) -> None:
        for connection in list(self._connections):
            try:
                await connection.send_json(data)
            except Exception:
                logger.exception("%s WebSocket send failed; dropping connection", self._name)
                self._connections.discard(connection)

    def start_heartbeat(self) -> None:
        """Idempotent — a second call while already running, or with
        heartbeats disabled (`heartbeat_interval_seconds=None`), is a no-op."""
        if self._heartbeat_task is not None or self._heartbeat_interval_seconds is None:
            return
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def stop_heartbeat(self) -> None:
        if self._heartbeat_task is None:
            return
        task = self._heartbeat_task
        self._heartbeat_task = None
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    async def _heartbeat_loop(self) -> None:
        interval = self._heartbeat_interval_seconds
        assert interval is not None  # start_heartbeat() already guarded this
        while True:
            await asyncio.sleep(interval)
            await self.broadcast({"type": "heartbeat"})
