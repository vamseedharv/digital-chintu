from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.repositories.reminder_repository import ReminderRepository

_REMIND_AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


def test_create_then_get_returns_the_stored_reminder(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    created = repo.create(title="Buy milk", description="2%", remind_at=_REMIND_AT)

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.title == "Buy milk"
    assert fetched.description == "2%"
    assert fetched.remind_at == _REMIND_AT
    assert fetched.completed is False
    assert fetched.fired_at is None
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_without_a_description_stores_none(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)

    assert repo.get(created.id).description is None  # type: ignore[union-attr]


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_every_reminder_ordered_by_remind_at(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    repo.create(title="later", description=None, remind_at=_REMIND_AT + timedelta(hours=2))
    repo.create(title="earlier", description=None, remind_at=_REMIND_AT)

    reminders = repo.get_all()

    assert [r.title for r in reminders] == ["earlier", "later"]


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    assert repo.get_all() == []


def test_update_changes_only_the_provided_fields(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    created = repo.create(title="Buy milk", description="2%", remind_at=_REMIND_AT)

    updated = repo.update(created.id, title="Buy oat milk")

    assert updated is not None
    assert updated.title == "Buy oat milk"
    assert updated.description == "2%"
    assert updated.remind_at == _REMIND_AT


def test_update_can_change_the_description(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    created = repo.create(title="Buy milk", description="2%", remind_at=_REMIND_AT)

    updated = repo.update(created.id, description="oat milk")

    assert updated is not None
    assert updated.description == "oat milk"
    assert updated.title == "Buy milk"


def test_update_can_change_remind_at_and_completed(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)
    new_time = _REMIND_AT + timedelta(days=1)

    updated = repo.update(created.id, remind_at=new_time, completed=True)

    assert updated is not None
    assert updated.remind_at == new_time
    assert updated.completed is True


def test_update_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    assert repo.update(999, title="whatever") is None


def test_delete_removes_an_existing_reminder_and_returns_true(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    assert repo.delete(999) is False


class TestGetDue:
    def test_a_past_unfired_incomplete_reminder_is_due(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)

        due = repo.get_due(now=_REMIND_AT + timedelta(minutes=1))

        assert [r.title for r in due] == ["Buy milk"]

    def test_a_future_reminder_is_not_due(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)

        due = repo.get_due(now=_REMIND_AT - timedelta(minutes=1))

        assert due == []

    def test_an_already_fired_reminder_is_not_due_again(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)
        repo.mark_fired(created.id, fired_at=_REMIND_AT)

        due = repo.get_due(now=_REMIND_AT + timedelta(minutes=1))

        assert due == []

    def test_a_completed_reminder_is_never_due(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)
        repo.update(created.id, completed=True)

        due = repo.get_due(now=_REMIND_AT + timedelta(minutes=1))

        assert due == []

    def test_due_reminders_are_ordered_by_remind_at(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        repo.create(title="second", description=None, remind_at=_REMIND_AT + timedelta(minutes=5))
        repo.create(title="first", description=None, remind_at=_REMIND_AT)

        due = repo.get_due(now=_REMIND_AT + timedelta(hours=1))

        assert [r.title for r in due] == ["first", "second"]


def test_mark_fired_sets_fired_at(db_session: Session) -> None:
    repo = ReminderRepository(db_session)
    created = repo.create(title="Buy milk", description=None, remind_at=_REMIND_AT)
    fired_time = _REMIND_AT + timedelta(seconds=1)

    updated = repo.mark_fired(created.id, fired_at=fired_time)

    assert updated is not None
    assert updated.fired_at == fired_time


def test_mark_fired_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = ReminderRepository(db_session)

    assert repo.mark_fired(999, fired_at=_REMIND_AT) is None
