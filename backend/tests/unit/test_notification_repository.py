from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.repositories.notification_repository import NotificationRepository


def test_create_then_get_returns_the_stored_notification(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    created = repo.create(title="Buy milk", body="2%", source="reminder")

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.title == "Buy milk"
    assert fetched.body == "2%"
    assert fetched.source == "reminder"
    assert fetched.created_at is not None
    assert fetched.read_at is None
    assert fetched.read is False


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_every_notification_newest_first(db_session: Session) -> None:
    repo = NotificationRepository(db_session)
    first = repo.create(title="first", body="", source="system")
    second = repo.create(title="second", body="", source="system")

    notifications = repo.get_all()

    assert [n.id for n in notifications] == [second.id, first.id]


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    assert repo.get_all() == []


def test_count_unread_counts_only_unread_notifications(db_session: Session) -> None:
    repo = NotificationRepository(db_session)
    repo.create(title="a", body="", source="system")
    read = repo.create(title="b", body="", source="system")
    repo.mark_read(read.id, read_at=read.created_at)

    assert repo.count_unread() == 1


class TestMarkRead:
    def test_mark_read_sets_read_at(self, db_session: Session) -> None:
        repo = NotificationRepository(db_session)
        created = repo.create(title="a", body="", source="system")

        updated = repo.mark_read(created.id, read_at=created.created_at)

        assert updated is not None
        assert updated.read_at == created.created_at
        assert updated.read is True

    def test_mark_read_with_none_marks_unread_again(self, db_session: Session) -> None:
        repo = NotificationRepository(db_session)
        created = repo.create(title="a", body="", source="system")
        repo.mark_read(created.id, read_at=created.created_at)

        updated = repo.mark_read(created.id, read_at=None)

        assert updated is not None
        assert updated.read_at is None
        assert updated.read is False

    def test_mark_read_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        repo = NotificationRepository(db_session)

        assert repo.mark_read(999, read_at=None) is None


def test_mark_all_read_marks_every_unread_notification_and_returns_the_count(
    db_session: Session,
) -> None:
    repo = NotificationRepository(db_session)
    first = repo.create(title="a", body="", source="system")
    second = repo.create(title="b", body="", source="system")
    repo.mark_read(second.id, read_at=second.created_at)

    count = repo.mark_all_read(read_at=first.created_at)

    assert count == 1
    assert repo.count_unread() == 0


def test_mark_all_read_is_a_no_op_when_nothing_is_unread(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    assert repo.mark_all_read(read_at=datetime.now(UTC)) == 0


def test_delete_removes_an_existing_notification_and_returns_true(db_session: Session) -> None:
    repo = NotificationRepository(db_session)
    created = repo.create(title="a", body="", source="system")

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    assert repo.delete(999) is False


def test_delete_all_removes_every_notification(db_session: Session) -> None:
    repo = NotificationRepository(db_session)
    repo.create(title="a", body="", source="system")
    repo.create(title="b", body="", source="system")

    repo.delete_all()

    assert repo.get_all() == []


def test_delete_all_is_a_no_op_when_nothing_is_stored(db_session: Session) -> None:
    repo = NotificationRepository(db_session)

    repo.delete_all()  # must not raise

    assert repo.get_all() == []


class TestPrune:
    def test_prune_keeps_only_the_most_recent_n(self, db_session: Session) -> None:
        repo = NotificationRepository(db_session)
        for i in range(5):
            repo.create(title=f"n{i}", body="", source="system")

        deleted = repo.prune(keep=2)

        assert deleted == 3
        assert [n.title for n in repo.get_all()] == ["n4", "n3"]

    def test_prune_is_a_no_op_when_under_the_limit(self, db_session: Session) -> None:
        repo = NotificationRepository(db_session)
        repo.create(title="a", body="", source="system")

        deleted = repo.prune(keep=200)

        assert deleted == 0
        assert len(repo.get_all()) == 1
