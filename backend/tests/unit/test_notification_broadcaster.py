import asyncio
from datetime import UTC, datetime

import pytest

from app.core.notifications.broadcaster import NotificationBroadcaster
from app.domain.notifications import NotificationRecord

_RECORD = NotificationRecord(
    id=1,
    title="Buy milk",
    body="2%",
    source="reminder",
    created_at=datetime(2026, 1, 1, 9, 0, tzinfo=UTC),
    read_at=None,
)


class _FakeConnection:
    def __init__(self, *, fails: bool = False) -> None:
        self.fails = fails
        self.received: list[dict[str, object]] = []

    async def send_json(self, data: dict[str, object]) -> None:
        if self.fails:
            raise RuntimeError("send failed")
        self.received.append(data)


@pytest.mark.asyncio
async def test_broadcast_sends_to_every_connected_client() -> None:
    broadcaster = NotificationBroadcaster()
    a, b = _FakeConnection(), _FakeConnection()
    broadcaster.connect(a)
    broadcaster.connect(b)

    await broadcaster.broadcast(_RECORD)

    assert a.received == [
        {
            "type": "notification",
            "id": 1,
            "title": "Buy milk",
            "body": "2%",
            "source": "reminder",
            "created_at": "2026-01-01T09:00:00+00:00",
            "read_at": None,
        }
    ]
    assert b.received == a.received


@pytest.mark.asyncio
async def test_broadcast_with_no_connections_is_a_no_op() -> None:
    broadcaster = NotificationBroadcaster()

    await broadcaster.broadcast(_RECORD)  # must not raise


@pytest.mark.asyncio
async def test_a_failing_connection_is_dropped_without_affecting_others() -> None:
    broadcaster = NotificationBroadcaster()
    failing = _FakeConnection(fails=True)
    healthy = _FakeConnection()
    broadcaster.connect(failing)
    broadcaster.connect(healthy)

    await broadcaster.broadcast(_RECORD)

    assert healthy.received != []
    # A second broadcast proves the failing connection was actually
    # removed, not just skipped once.
    healthy.received.clear()
    await broadcaster.broadcast(_RECORD)
    assert healthy.received != []


def test_disconnect_removes_a_connection() -> None:
    broadcaster = NotificationBroadcaster()
    connection = _FakeConnection()
    broadcaster.connect(connection)

    broadcaster.disconnect(connection)

    assert connection not in broadcaster._connections  # noqa: SLF001


def test_disconnect_is_a_no_op_for_an_unknown_connection() -> None:
    broadcaster = NotificationBroadcaster()

    broadcaster.disconnect(_FakeConnection())  # must not raise


@pytest.mark.asyncio
async def test_the_heartbeat_interval_is_threaded_through_to_the_shared_registry() -> None:
    # 052_Cloud_Voice_Endpoints (052c): NotificationBroadcaster gained a
    # start()/stop() lifecycle solely to own the shared registry's
    # heartbeat (see app/core/ws_registry.py) — it still has no event-bus
    # subscription of its own, unlike ConversationRuntime's.
    broadcaster = NotificationBroadcaster(heartbeat_interval_seconds=0.01)
    connection = _FakeConnection()
    broadcaster.connect(connection)

    await broadcaster.start()
    try:
        async with asyncio.timeout(1):
            while len(connection.received) < 2:
                await asyncio.sleep(0.005)
    finally:
        await broadcaster.stop()

    assert all(message == {"type": "heartbeat"} for message in connection.received)


@pytest.mark.asyncio
async def test_start_is_idempotent() -> None:
    broadcaster = NotificationBroadcaster(heartbeat_interval_seconds=None)

    await broadcaster.start()
    await broadcaster.start()  # must not raise or spawn a second task

    await broadcaster.stop()


@pytest.mark.asyncio
async def test_stop_clears_connections() -> None:
    broadcaster = NotificationBroadcaster(heartbeat_interval_seconds=None)
    broadcaster.connect(_FakeConnection())
    await broadcaster.start()

    await broadcaster.stop()

    assert broadcaster._connections == frozenset()  # noqa: SLF001
