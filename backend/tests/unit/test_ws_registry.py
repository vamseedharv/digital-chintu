"""ConnectionRegistry tests (052_Cloud_Voice_Endpoints, 052c). Uses a tiny
fake connection object — no real WebSocket/TestClient needed, same pattern
`test_conversation_runtime.py`/`test_notification_broadcaster.py` already
established for their own (now-removed) copies of this logic."""

import asyncio
from collections.abc import Callable

import pytest

from app.core.ws_registry import ConnectionRegistry


class _FakeConnection:
    def __init__(self, *, fail: bool = False) -> None:
        self.received: list[dict[str, object]] = []
        self._fail = fail

    async def send_json(self, data: dict[str, object]) -> None:
        if self._fail:
            raise RuntimeError("connection closed")
        self.received.append(data)


@pytest.mark.asyncio
async def test_broadcast_sends_to_every_connected_client() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")
    a, b = _FakeConnection(), _FakeConnection()
    registry.connect(a)
    registry.connect(b)

    await registry.broadcast({"type": "notification", "id": 1})

    assert a.received == [{"type": "notification", "id": 1}]
    assert b.received == a.received


@pytest.mark.asyncio
async def test_broadcast_with_no_connections_is_a_no_op() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")

    await registry.broadcast({"type": "notification"})  # must not raise


@pytest.mark.asyncio
async def test_a_failing_connection_is_dropped_without_affecting_others() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")
    broken = _FakeConnection(fail=True)
    working = _FakeConnection()
    registry.connect(broken)
    registry.connect(working)

    await registry.broadcast({"type": "x"})
    assert len(working.received) == 1
    assert broken not in registry.connections

    # A second broadcast proves the failing connection was actually
    # removed, not just skipped once.
    await registry.broadcast({"type": "x"})
    assert len(working.received) == 2


def test_disconnect_removes_a_connection() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")
    connection = _FakeConnection()
    registry.connect(connection)

    registry.disconnect(connection)

    assert connection not in registry.connections


def test_disconnect_is_a_no_op_for_an_unknown_connection() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")

    registry.disconnect(_FakeConnection())  # must not raise


def test_clear_removes_every_connection() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")
    registry.connect(_FakeConnection())
    registry.connect(_FakeConnection())

    registry.clear()

    assert registry.connections == frozenset()


@pytest.mark.asyncio
async def test_heartbeat_periodically_broadcasts_to_every_connection() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(
        name="test", heartbeat_interval_seconds=0.01
    )
    connection = _FakeConnection()
    registry.connect(connection)

    registry.start_heartbeat()
    try:
        await asyncio.wait_for(_wait_until(lambda: len(connection.received) >= 2), timeout=1)
    finally:
        await registry.stop_heartbeat()

    assert all(message == {"type": "heartbeat"} for message in connection.received)


@pytest.mark.asyncio
async def test_stop_heartbeat_is_a_no_op_when_never_started() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(name="test")

    await registry.stop_heartbeat()  # must not raise


@pytest.mark.asyncio
async def test_start_heartbeat_is_idempotent() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(
        name="test", heartbeat_interval_seconds=0.01
    )
    registry.start_heartbeat()
    first_task = registry._heartbeat_task  # noqa: SLF001

    registry.start_heartbeat()

    assert registry._heartbeat_task is first_task  # noqa: SLF001
    await registry.stop_heartbeat()


@pytest.mark.asyncio
async def test_heartbeat_disabled_when_interval_is_none() -> None:
    registry: ConnectionRegistry[_FakeConnection] = ConnectionRegistry(
        name="test", heartbeat_interval_seconds=None
    )

    registry.start_heartbeat()

    assert registry._heartbeat_task is None  # noqa: SLF001


async def _wait_until(predicate: Callable[[], bool], *, poll_interval: float = 0.005) -> None:
    while not predicate():
        await asyncio.sleep(poll_interval)
