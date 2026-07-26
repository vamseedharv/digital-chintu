from sqlalchemy.orm import Session

from app.repositories.note_repository import NoteRepository


def test_create_then_get_returns_the_stored_note(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    created = repo.create(title="Groceries", body="Milk, eggs, bread")

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.title == "Groceries"
    assert fetched.body == "Milk, eggs, bread"
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_without_a_title_stores_none(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    created = repo.create(title=None, body="Just some thoughts")

    assert repo.get(created.id).title is None  # type: ignore[union-attr]


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    assert repo.get_all() == []


def test_get_all_orders_by_most_recently_updated_first(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    first = repo.create(title="first", body="a")
    repo.create(title="second", body="b")
    repo.update(first.id, body="a, edited")

    notes = repo.get_all()

    assert [n.title for n in notes] == ["first", "second"]


class TestSearchFilter:
    def test_matches_a_query_in_the_title(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title="Grocery list", body="stuff to buy")
        repo.create(title="Meeting notes", body="stuff discussed")

        results = repo.get_all(query="grocery")

        assert [n.title for n in results] == ["Grocery list"]

    def test_matches_a_query_in_the_body(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title="Grocery list", body="milk and eggs")
        repo.create(title="Meeting notes", body="discussed the roadmap")

        results = repo.get_all(query="roadmap")

        assert [n.title for n in results] == ["Meeting notes"]

    def test_is_case_insensitive(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title="Grocery List", body="milk")

        results = repo.get_all(query="GROCERY")

        assert len(results) == 1

    def test_matches_a_query_in_the_body_of_an_untitled_note(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title=None, body="remember to call the dentist")

        results = repo.get_all(query="dentist")

        assert len(results) == 1

    def test_no_match_returns_an_empty_list(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title="Grocery list", body="milk and eggs")

        results = repo.get_all(query="asdkfjhaslkdjfh")

        assert results == []

    def test_a_blank_query_returns_every_note(self, db_session: Session) -> None:
        repo = NoteRepository(db_session)
        repo.create(title="a", body="a")
        repo.create(title="b", body="b")

        assert len(repo.get_all(query="")) == 2
        assert len(repo.get_all(query=None)) == 2


def test_update_changes_only_the_provided_fields(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    created = repo.create(title="Groceries", body="Milk, eggs")

    updated = repo.update(created.id, body="Milk, eggs, bread")

    assert updated is not None
    assert updated.title == "Groceries"
    assert updated.body == "Milk, eggs, bread"


def test_update_can_set_title_when_provided(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    created = repo.create(title=None, body="stuff")

    updated = repo.update(created.id, title="Now titled", title_provided=True)

    assert updated is not None
    assert updated.title == "Now titled"


def test_update_can_clear_title_when_explicitly_provided_as_none(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    created = repo.create(title="Groceries", body="Milk")

    updated = repo.update(created.id, title=None, title_provided=True)

    assert updated is not None
    assert updated.title is None


def test_update_leaves_title_unchanged_when_not_provided(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    created = repo.create(title="Groceries", body="Milk")

    updated = repo.update(created.id, body="Milk, eggs")

    assert updated is not None
    assert updated.title == "Groceries"


def test_update_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    assert repo.update(999, body="whatever") is None


def test_delete_removes_an_existing_note_and_returns_true(db_session: Session) -> None:
    repo = NoteRepository(db_session)
    created = repo.create(title=None, body="stuff")

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = NoteRepository(db_session)

    assert repo.delete(999) is False
