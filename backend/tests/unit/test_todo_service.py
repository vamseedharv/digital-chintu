from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.repositories.todo_repository import TodoRepository
from app.services.todo_service import TodoService

_DUE_AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


def _service(db_session: Session) -> TodoService:
    return TodoService(TodoRepository(db_session))


class TestCreateTodo:
    def test_create_then_get_round_trips(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_todo(title="Buy milk", description="2%", due_at=_DUE_AT)

        fetched = service.get_todo(created.id)
        assert fetched is not None
        assert fetched.title == "Buy milk"
        assert fetched.description == "2%"
        assert fetched.due_at == _DUE_AT

    def test_create_without_a_due_date_stores_none(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_todo(title="Buy milk", description=None, due_at=None)

        assert created.due_at is None

    def test_create_strips_the_title(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_todo(title="  Buy milk  ", description=None, due_at=None)

        assert created.title == "Buy milk"

    @pytest.mark.parametrize("title", ["", "   "])
    def test_create_rejects_a_blank_title(self, db_session: Session, title: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="title"):
            service.create_todo(title=title, description=None, due_at=None)

    def test_create_rejects_an_overly_long_title(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="title"):
            service.create_todo(title="x" * 201, description=None, due_at=None)

    def test_create_rejects_an_overly_long_description(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="description"):
            service.create_todo(title="Buy milk", description="x" * 2001, due_at=None)

    def test_create_rejects_a_naive_due_at(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="timezone"):
            service.create_todo(
                title="Buy milk", description=None, due_at=datetime(2026, 1, 1, 9, 0)
            )

    def test_create_normalizes_a_non_utc_offset_to_utc(self, db_session: Session) -> None:
        service = _service(db_session)
        plus_five_thirty = timezone(timedelta(hours=5, minutes=30))
        due_at = datetime(2026, 1, 1, 14, 30, tzinfo=plus_five_thirty)

        created = service.create_todo(title="Buy milk", description=None, due_at=due_at)

        assert created.due_at == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


class TestUpdateTodo:
    def test_update_changes_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description="2%", due_at=_DUE_AT)

        updated = service.update_todo(created.id, title="Buy oat milk")

        assert updated is not None
        assert updated.title == "Buy oat milk"
        assert updated.description == "2%"
        assert updated.due_at == _DUE_AT

    def test_update_rejects_a_naive_due_at(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=None)

        with pytest.raises(ValueError, match="timezone"):
            service.update_todo(
                created.id, due_at=datetime(2026, 1, 2, 9, 0), due_at_provided=True
            )

    def test_update_can_set_a_due_date(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=None)

        updated = service.update_todo(created.id, due_at=_DUE_AT, due_at_provided=True)

        assert updated is not None
        assert updated.due_at == _DUE_AT

    def test_update_can_clear_a_due_date(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=_DUE_AT)

        updated = service.update_todo(created.id, due_at=None, due_at_provided=True)

        assert updated is not None
        assert updated.due_at is None

    def test_update_leaves_due_at_unchanged_when_not_provided(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=_DUE_AT)

        updated = service.update_todo(created.id, title="Buy oat milk")

        assert updated is not None
        assert updated.due_at == _DUE_AT

    def test_update_can_mark_completed(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=None)

        updated = service.update_todo(created.id, completed=True)

        assert updated is not None
        assert updated.completed is True

    def test_update_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.update_todo(999, title="whatever") is None


class TestDeleteTodo:
    def test_delete_removes_an_existing_todo(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_todo(title="Buy milk", description=None, due_at=None)

        assert service.delete_todo(created.id) is True
        assert service.get_todo(created.id) is None

    def test_delete_returns_false_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.delete_todo(999) is False


class TestListTodos:
    def test_list_returns_every_todo(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_todo(title="a", description=None, due_at=None)
        service.create_todo(title="b", description=None, due_at=None)

        assert {t.title for t in service.list_todos()} == {"a", "b"}

    def test_list_returns_an_empty_list_when_nothing_is_stored(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.list_todos() == []
