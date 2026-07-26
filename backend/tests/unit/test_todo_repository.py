from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.repositories.todo_repository import TodoRepository

_DUE_AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


def test_create_then_get_returns_the_stored_todo(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    created = repo.create(title="Buy milk", description="2%", due_at=_DUE_AT)

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.title == "Buy milk"
    assert fetched.description == "2%"
    assert fetched.due_at == _DUE_AT
    assert fetched.completed is False
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_without_a_due_date_stores_none(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    created = repo.create(title="Buy milk", description=None, due_at=None)

    assert repo.get(created.id).due_at is None  # type: ignore[union-attr]


def test_create_without_a_description_stores_none(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    created = repo.create(title="Buy milk", description=None, due_at=None)

    assert repo.get(created.id).description is None  # type: ignore[union-attr]


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    assert repo.get_all() == []


def test_get_all_orders_by_due_at_with_undated_items_last(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    repo.create(title="no due date", description=None, due_at=None)
    repo.create(title="later", description=None, due_at=_DUE_AT + timedelta(hours=2))
    repo.create(title="earlier", description=None, due_at=_DUE_AT)

    todos = repo.get_all()

    assert [t.title for t in todos] == ["earlier", "later", "no due date"]


def test_update_changes_only_the_provided_fields(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description="2%", due_at=_DUE_AT)

    updated = repo.update(created.id, title="Buy oat milk")

    assert updated is not None
    assert updated.title == "Buy oat milk"
    assert updated.description == "2%"
    assert updated.due_at == _DUE_AT


def test_update_can_change_the_description(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description="2%", due_at=None)

    updated = repo.update(created.id, description="oat milk")

    assert updated is not None
    assert updated.description == "oat milk"


def test_update_can_set_due_at_when_provided(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description=None, due_at=None)

    updated = repo.update(created.id, due_at=_DUE_AT, due_at_provided=True)

    assert updated is not None
    assert updated.due_at == _DUE_AT


def test_update_can_clear_due_at_when_explicitly_provided_as_none(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description=None, due_at=_DUE_AT)

    updated = repo.update(created.id, due_at=None, due_at_provided=True)

    assert updated is not None
    assert updated.due_at is None


def test_update_leaves_due_at_unchanged_when_not_provided(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description=None, due_at=_DUE_AT)

    updated = repo.update(created.id, title="Buy oat milk")

    assert updated is not None
    assert updated.due_at == _DUE_AT


def test_update_can_change_completed(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description=None, due_at=None)

    updated = repo.update(created.id, completed=True)

    assert updated is not None
    assert updated.completed is True


def test_update_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    assert repo.update(999, title="whatever") is None


def test_delete_removes_an_existing_todo_and_returns_true(db_session: Session) -> None:
    repo = TodoRepository(db_session)
    created = repo.create(title="Buy milk", description=None, due_at=None)

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = TodoRepository(db_session)

    assert repo.delete(999) is False
