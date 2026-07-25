from datetime import datetime, time, timedelta

import pytest
from sqlalchemy.orm import Session

from app.domain.alarms import Weekday
from app.repositories.alarm_repository import AlarmRepository
from app.services.alarm_service import AlarmService

_TIME_OF_DAY = time(7, 0)
_WEEKDAYS = frozenset({Weekday.MONDAY})


def _service(db_session: Session, **kwargs: float) -> AlarmService:
    return AlarmService(AlarmRepository(db_session), **kwargs)


class TestCreateAlarm:
    def test_create_then_get_round_trips(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        fetched = service.get_alarm(created.id)
        assert fetched is not None
        assert fetched.label == "Wake up"
        assert fetched.time_of_day == _TIME_OF_DAY
        assert fetched.days_of_week == _WEEKDAYS
        assert fetched.enabled is True

    def test_create_strips_the_label(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_alarm(
            label="  Wake up  ", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        assert created.label == "Wake up"

    @pytest.mark.parametrize("label", ["", "   "])
    def test_create_rejects_a_blank_label(self, db_session: Session, label: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="label"):
            service.create_alarm(label=label, time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    def test_create_rejects_an_overly_long_label(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="label"):
            service.create_alarm(label="x" * 201, time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    def test_create_rejects_an_empty_days_of_week(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="days_of_week"):
            service.create_alarm(
                label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=frozenset()
            )

    def test_create_can_start_disabled(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS, enabled=False
        )

        assert created.enabled is False


class TestUpdateAlarm:
    def test_update_changes_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        updated = service.update_alarm(created.id, label="Wake up early")

        assert updated is not None
        assert updated.label == "Wake up early"
        assert updated.time_of_day == _TIME_OF_DAY

    def test_update_rejects_an_empty_days_of_week(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        with pytest.raises(ValueError, match="days_of_week"):
            service.update_alarm(created.id, days_of_week=frozenset())

    def test_update_can_toggle_enabled(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        updated = service.update_alarm(created.id, enabled=False)

        assert updated is not None
        assert updated.enabled is False

    def test_update_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.update_alarm(999, label="whatever") is None


class TestDeleteAlarm:
    def test_delete_removes_an_existing_alarm(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_alarm(
            label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS
        )

        assert service.delete_alarm(created.id) is True
        assert service.get_alarm(created.id) is None

    def test_delete_returns_false_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.delete_alarm(999) is False


class TestListAlarms:
    def test_list_returns_every_alarm(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_alarm(label="a", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)
        service.create_alarm(label="b", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

        assert {a.label for a in service.list_alarms()} == {"a", "b"}

    def test_list_returns_an_empty_list_when_nothing_is_stored(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.list_alarms() == []


class TestPopDueAlarms:
    def test_a_due_alarm_is_marked_fired_and_returned(self, db_session: Session) -> None:
        service = _service(db_session)
        # 2026-01-05 is a Monday.
        service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )

        fired = service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 1, 0))

        assert len(fired) == 1
        assert fired[0].label == "Wake up"
        assert fired[0].last_fired_at is not None

    def test_popping_twice_the_same_day_only_fires_once(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )

        first = service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 0, 30))
        second = service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 1, 0))

        assert len(first) == 1
        assert second == []

    def test_fires_again_on_the_next_occurrence(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )
        service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 0, 0))

        # 2026-01-12 is the following Monday.
        fired = service.pop_due_alarms(now=datetime(2026, 1, 12, 7, 0, 0))

        assert len(fired) == 1

    def test_a_disabled_day_is_never_popped(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )

        # 2026-01-06 is a Tuesday.
        fired = service.pop_due_alarms(now=datetime(2026, 1, 6, 7, 0, 0))

        assert fired == []

    def test_a_disabled_alarm_is_never_popped(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )
        service.update_alarm(created.id, enabled=False)

        fired = service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 0, 0))

        assert fired == []

    def test_respects_a_custom_grace_period(self, db_session: Session) -> None:
        service = _service(db_session, grace_period_seconds=60.0)
        service.create_alarm(
            label="Wake up", time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY})
        )

        # Two minutes late — outside a 60-second grace period.
        fired = service.pop_due_alarms(now=datetime(2026, 1, 5, 7, 2, 0))

        assert fired == []

    def test_defaults_now_to_the_real_current_time_when_not_given(
        self, db_session: Session
    ) -> None:
        service = _service(db_session, grace_period_seconds=300.0)
        recent = (datetime.now() - timedelta(seconds=5)).replace(microsecond=0)
        service.create_alarm(
            label="Wake up",
            time_of_day=recent.time(),
            days_of_week=frozenset(Weekday),
        )

        fired = service.pop_due_alarms()

        assert len(fired) == 1
