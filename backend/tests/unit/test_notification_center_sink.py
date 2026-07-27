from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy.orm import Session

from app.core.notifications.notification_center_sink import NotificationCenterSink
from app.domain.notifications import Notification, NotificationRecord
from app.repositories.notification_repository import NotificationRepository


class _FakeBroadcaster:
    def __init__(self) -> None:
        self.broadcasted: list[NotificationRecord] = []

    async def broadcast(self, record: NotificationRecord) -> None:
        self.broadcasted.append(record)


@pytest.mark.asyncio
async def test_notify_persists_and_broadcasts_the_record(db_session: Session) -> None:
    broadcaster = _FakeBroadcaster()

    @contextmanager
    def get_db_session() -> Iterator[Session]:
        yield db_session

    sink = NotificationCenterSink(get_db_session=get_db_session, broadcaster=broadcaster)

    await sink.notify(Notification(title="Buy milk", body="2%", source="reminder"))

    assert len(broadcaster.broadcasted) == 1
    record = broadcaster.broadcasted[0]
    assert record.title == "Buy milk"
    assert record.body == "2%"
    assert record.source == "reminder"


@pytest.mark.asyncio
async def test_notify_prunes_beyond_the_configured_history_limit(db_session: Session) -> None:
    broadcaster = _FakeBroadcaster()

    @contextmanager
    def get_db_session() -> Iterator[Session]:
        yield db_session

    sink = NotificationCenterSink(
        get_db_session=get_db_session,
        broadcaster=broadcaster,
        history_limit=1,
    )

    await sink.notify(Notification(title="a", body="", source="system"))
    await sink.notify(Notification(title="b", body="", source="system"))

    remaining = NotificationRepository(db_session).get_all()
    assert [n.title for n in remaining] == ["b"]


@pytest.mark.asyncio
async def test_broadcaster_receives_the_actual_persisted_record_with_an_id(
    db_session: Session,
) -> None:
    broadcaster = _FakeBroadcaster()

    @contextmanager
    def get_db_session() -> Iterator[Session]:
        yield db_session

    sink = NotificationCenterSink(get_db_session=get_db_session, broadcaster=broadcaster)

    await sink.notify(Notification(title="a", body="", source="system"))

    assert broadcaster.broadcasted[0].id is not None
