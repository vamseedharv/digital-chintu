from datetime import datetime, time

from sqlalchemy.orm import Session

from app.domain.alarms import Weekday
from app.repositories.alarm_repository import AlarmRepository

_TIME_OF_DAY = time(7, 0)
_WEEKDAYS = frozenset({Weekday.MONDAY, Weekday.WEDNESDAY, Weekday.FRIDAY})


def test_create_then_get_returns_the_stored_alarm(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.label == "Wake up"
    assert fetched.time_of_day == _TIME_OF_DAY
    assert fetched.days_of_week == _WEEKDAYS
    assert fetched.enabled is True
    assert fetched.last_fired_at is None
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_can_start_disabled(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    created = repo.create(
        label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS, enabled=False
    )

    assert created.enabled is False


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_every_alarm_ordered_by_time_of_day(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    repo.create(label="later", time_of_day=time(9, 0), days_of_week=_WEEKDAYS)
    repo.create(label="earlier", time_of_day=time(6, 0), days_of_week=_WEEKDAYS)

    alarms = repo.get_all()

    assert [a.label for a in alarms] == ["earlier", "later"]


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    assert repo.get_all() == []


def test_update_changes_only_the_provided_fields(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    updated = repo.update(created.id, label="Wake up early")

    assert updated is not None
    assert updated.label == "Wake up early"
    assert updated.time_of_day == _TIME_OF_DAY
    assert updated.days_of_week == _WEEKDAYS


def test_update_can_change_days_of_week_and_time_of_day(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)
    new_days = frozenset({Weekday.SATURDAY, Weekday.SUNDAY})

    updated = repo.update(created.id, time_of_day=time(8, 30), days_of_week=new_days)

    assert updated is not None
    assert updated.time_of_day == time(8, 30)
    assert updated.days_of_week == new_days


def test_update_can_change_enabled(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    updated = repo.update(created.id, enabled=False)

    assert updated is not None
    assert updated.enabled is False


def test_update_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    assert repo.update(999, label="whatever") is None


def test_delete_removes_an_existing_alarm_and_returns_true(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    assert repo.delete(999) is False


def test_mark_fired_sets_last_fired_at(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=_WEEKDAYS)
    fired_time = datetime(2026, 1, 5, 7, 0, 0)

    updated = repo.mark_fired(created.id, fired_at=fired_time)

    assert updated is not None
    assert updated.last_fired_at == fired_time


def test_mark_fired_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    assert repo.mark_fired(999, fired_at=datetime(2026, 1, 5, 7, 0, 0)) is None


def test_days_of_week_round_trips_through_a_single_day(db_session: Session) -> None:
    repo = AlarmRepository(db_session)

    created = repo.create(
        label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=frozenset({Weekday.SUNDAY})
    )

    assert repo.get(created.id).days_of_week == frozenset({Weekday.SUNDAY})  # type: ignore[union-attr]


def test_days_of_week_round_trips_through_all_seven_days(db_session: Session) -> None:
    repo = AlarmRepository(db_session)
    every_day = frozenset(Weekday)

    created = repo.create(label="Wake up", time_of_day=_TIME_OF_DAY, days_of_week=every_day)

    assert repo.get(created.id).days_of_week == every_day  # type: ignore[union-attr]
