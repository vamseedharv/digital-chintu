from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.repositories.reminder_repository import ReminderRepository
from app.services.reminder_service import ReminderService

_REMIND_AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


def _service(db_session: Session) -> ReminderService:
    return ReminderService(ReminderRepository(db_session))


class TestCreateReminder:
    def test_create_then_get_round_trips(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_reminder(title="Buy milk", description="2%", remind_at=_REMIND_AT)

        fetched = service.get_reminder(created.id)
        assert fetched is not None
        assert fetched.title == "Buy milk"
        assert fetched.description == "2%"
        assert fetched.remind_at == _REMIND_AT

    def test_create_strips_the_title(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_reminder(
            title="  Buy milk  ", description=None, remind_at=_REMIND_AT
        )

        assert created.title == "Buy milk"

    @pytest.mark.parametrize("title", ["", "   "])
    def test_create_rejects_a_blank_title(self, db_session: Session, title: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="title"):
            service.create_reminder(title=title, description=None, remind_at=_REMIND_AT)

    def test_create_rejects_an_overly_long_title(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="title"):
            service.create_reminder(title="x" * 201, description=None, remind_at=_REMIND_AT)

    def test_create_rejects_an_overly_long_description(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="description"):
            service.create_reminder(title="Buy milk", description="x" * 2001, remind_at=_REMIND_AT)

    def test_create_rejects_a_naive_remind_at(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="timezone"):
            service.create_reminder(
                title="Buy milk", description=None, remind_at=datetime(2026, 1, 1, 9, 0)
            )

    def test_create_normalizes_a_non_utc_offset_to_utc(self, db_session: Session) -> None:
        service = _service(db_session)
        plus_five_thirty = timezone(timedelta(hours=5, minutes=30))
        remind_at = datetime(2026, 1, 1, 14, 30, tzinfo=plus_five_thirty)

        created = service.create_reminder(title="Buy milk", description=None, remind_at=remind_at)

        assert created.remind_at == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


class TestUpdateReminder:
    def test_update_changes_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_reminder(title="Buy milk", description="2%", remind_at=_REMIND_AT)

        updated = service.update_reminder(created.id, title="Buy oat milk")

        assert updated is not None
        assert updated.title == "Buy oat milk"
        assert updated.description == "2%"

    def test_update_rejects_a_naive_remind_at(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)

        with pytest.raises(ValueError, match="timezone"):
            service.update_reminder(created.id, remind_at=datetime(2026, 1, 2, 9, 0))

    def test_update_can_mark_completed(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)

        updated = service.update_reminder(created.id, completed=True)

        assert updated is not None
        assert updated.completed is True

    def test_update_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.update_reminder(999, title="whatever") is None


class TestDeleteReminder:
    def test_delete_removes_an_existing_reminder(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)

        assert service.delete_reminder(created.id) is True
        assert service.get_reminder(created.id) is None

    def test_delete_returns_false_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.delete_reminder(999) is False


class TestListReminders:
    def test_list_returns_every_reminder(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_reminder(title="a", description=None, remind_at=_REMIND_AT)
        service.create_reminder(title="b", description=None, remind_at=_REMIND_AT)

        assert {r.title for r in service.list_reminders()} == {"a", "b"}

    def test_list_returns_an_empty_list_when_nothing_is_stored(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.list_reminders() == []


class TestPopDueReminders:
    def test_a_due_reminder_is_marked_fired_and_returned(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)

        fired = service.pop_due_reminders(now=_REMIND_AT + timedelta(minutes=1))

        assert len(fired) == 1
        assert fired[0].title == "Buy milk"
        assert fired[0].fired_at is not None

    def test_popping_twice_only_fires_once(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)
        now = _REMIND_AT + timedelta(minutes=1)

        first = service.pop_due_reminders(now=now)
        second = service.pop_due_reminders(now=now + timedelta(minutes=1))

        assert len(first) == 1
        assert second == []

    def test_a_future_reminder_is_not_popped(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)

        fired = service.pop_due_reminders(now=_REMIND_AT - timedelta(minutes=1))

        assert fired == []

    def test_a_completed_reminder_is_never_popped(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_reminder(title="Buy milk", description=None, remind_at=_REMIND_AT)
        service.update_reminder(created.id, completed=True)

        fired = service.pop_due_reminders(now=_REMIND_AT + timedelta(minutes=1))

        assert fired == []

    def test_defaults_now_to_the_real_current_time_when_not_given(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        service.create_reminder(
            title="Past reminder",
            description=None,
            remind_at=datetime.now(UTC) - timedelta(days=1),
        )

        fired = service.pop_due_reminders()

        assert len(fired) == 1
