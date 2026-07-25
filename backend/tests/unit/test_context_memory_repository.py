from sqlalchemy.orm import Session

from app.repositories.context_memory_repository import ContextMemoryRepository


def test_get_returns_none_for_an_unset_key(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    assert repo.get("favorite_team") is None


def test_set_then_get_returns_the_stored_fact(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    repo.set("favorite_team", "Warriors", source="intent:favorite_team")

    fact = repo.get("favorite_team")
    assert fact is not None
    assert fact.key == "favorite_team"
    assert fact.value == "Warriors"
    assert fact.source == "intent:favorite_team"
    assert fact.created_at is not None
    assert fact.updated_at is not None


def test_set_with_no_source_stores_none(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    repo.set("favorite_team", "Warriors", source=None)

    assert repo.get("favorite_team").source is None  # type: ignore[union-attr]


def test_set_on_an_existing_key_overwrites_value_and_source(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    repo.set("favorite_team", "Warriors", source="intent:a")
    repo.set("favorite_team", "Celtics", source="intent:b")

    fact = repo.get("favorite_team")
    assert fact is not None
    assert fact.value == "Celtics"
    assert fact.source == "intent:b"


def test_updating_an_existing_key_preserves_its_original_created_at(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    repo.set("favorite_team", "Warriors", source=None)
    first_created_at = repo.get("favorite_team").created_at  # type: ignore[union-attr]

    repo.set("favorite_team", "Celtics", source=None)
    second_created_at = repo.get("favorite_team").created_at  # type: ignore[union-attr]

    assert first_created_at == second_created_at


def test_get_all_returns_every_stored_fact_ordered_by_key(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)
    repo.set("z_fact", "last", source=None)
    repo.set("a_fact", "first", source=None)

    facts = repo.get_all()

    assert [fact.key for fact in facts] == ["a_fact", "z_fact"]


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    assert repo.get_all() == []


def test_delete_removes_an_existing_key_and_returns_true(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)
    repo.set("favorite_team", "Warriors", source=None)

    deleted = repo.delete("favorite_team")

    assert deleted is True
    assert repo.get("favorite_team") is None


def test_delete_returns_false_for_an_unknown_key(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    assert repo.delete("never-seen") is False


def test_clear_all_removes_every_fact_and_returns_the_count(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)
    repo.set("a_fact", "1", source=None)
    repo.set("b_fact", "2", source=None)

    deleted_count = repo.clear_all()

    assert deleted_count == 2
    assert repo.get_all() == []


def test_clear_all_returns_zero_when_nothing_is_stored(db_session: Session) -> None:
    repo = ContextMemoryRepository(db_session)

    assert repo.clear_all() == 0


def test_writes_are_visible_to_a_second_repository_on_the_same_session(
    db_session: Session,
) -> None:
    ContextMemoryRepository(db_session).set("favorite_team", "Warriors", source=None)

    assert ContextMemoryRepository(db_session).get("favorite_team").value == "Warriors"  # type: ignore[union-attr]
