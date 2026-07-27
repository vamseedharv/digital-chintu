from sqlalchemy.orm import Session

from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService


def test_record_notification_persists_and_returns_it(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))

    record = service.record_notification(title="Buy milk", body="2%", source="reminder")

    assert record.title == "Buy milk"
    assert record.body == "2%"
    assert record.source == "reminder"
    assert record.read is False


def test_record_notification_prunes_beyond_the_configured_history_limit(
    db_session: Session,
) -> None:
    service = NotificationService(NotificationRepository(db_session), history_limit=2)

    service.record_notification(title="a", body="", source="system")
    service.record_notification(title="b", body="", source="system")
    service.record_notification(title="c", body="", source="system")

    titles = [n.title for n in service.list_notifications()]
    assert titles == ["c", "b"]


def test_list_notifications_returns_everything_stored(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))
    service.record_notification(title="a", body="", source="system")
    service.record_notification(title="b", body="", source="system")

    assert len(service.list_notifications()) == 2


def test_get_unread_count_reflects_only_unread_notifications(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))
    service.record_notification(title="a", body="", source="system")
    record = service.record_notification(title="b", body="", source="system")
    service.mark_read(record.id)

    assert service.get_unread_count() == 1


class TestMarkRead:
    def test_mark_read_defaults_to_marking_read(self, db_session: Session) -> None:
        service = NotificationService(NotificationRepository(db_session))
        record = service.record_notification(title="a", body="", source="system")

        updated = service.mark_read(record.id)

        assert updated is not None
        assert updated.read is True

    def test_mark_read_false_marks_unread_again(self, db_session: Session) -> None:
        service = NotificationService(NotificationRepository(db_session))
        record = service.record_notification(title="a", body="", source="system")
        service.mark_read(record.id)

        updated = service.mark_read(record.id, read=False)

        assert updated is not None
        assert updated.read is False

    def test_mark_read_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = NotificationService(NotificationRepository(db_session))

        assert service.mark_read(999) is None


def test_mark_all_read_marks_every_unread_notification(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))
    service.record_notification(title="a", body="", source="system")
    service.record_notification(title="b", body="", source="system")

    count = service.mark_all_read()

    assert count == 2
    assert service.get_unread_count() == 0


def test_delete_notification_removes_it_and_returns_true(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))
    record = service.record_notification(title="a", body="", source="system")

    assert service.delete_notification(record.id) is True
    assert service.list_notifications() == []


def test_delete_notification_returns_false_for_an_unknown_id(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))

    assert service.delete_notification(999) is False


def test_clear_all_removes_every_notification(db_session: Session) -> None:
    service = NotificationService(NotificationRepository(db_session))
    service.record_notification(title="a", body="", source="system")
    service.record_notification(title="b", body="", source="system")

    service.clear_all()

    assert service.list_notifications() == []
