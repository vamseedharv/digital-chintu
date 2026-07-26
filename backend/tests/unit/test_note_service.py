import pytest
from sqlalchemy.orm import Session

from app.repositories.note_repository import NoteRepository
from app.services.note_service import NoteService


def _service(db_session: Session) -> NoteService:
    return NoteService(NoteRepository(db_session))


class TestCreateNote:
    def test_create_then_get_round_trips(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_note(title="Groceries", body="Milk, eggs")

        fetched = service.get_note(created.id)
        assert fetched is not None
        assert fetched.title == "Groceries"
        assert fetched.body == "Milk, eggs"

    def test_create_without_a_title_stores_none(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_note(title=None, body="stuff")

        assert created.title is None

    def test_create_strips_the_title(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_note(title="  Groceries  ", body="Milk")

        assert created.title == "Groceries"

    def test_create_treats_a_blank_title_as_no_title(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_note(title="   ", body="Milk")

        assert created.title is None

    def test_create_rejects_an_overly_long_title(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="title"):
            service.create_note(title="x" * 201, body="Milk")

    @pytest.mark.parametrize("body", ["", "   "])
    def test_create_rejects_a_blank_body(self, db_session: Session, body: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="body"):
            service.create_note(title=None, body=body)

    def test_create_rejects_an_overly_long_body(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="body"):
            service.create_note(title=None, body="x" * 10_001)


class TestUpdateNote:
    def test_update_changes_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title="Groceries", body="Milk")

        updated = service.update_note(created.id, body="Milk, eggs")

        assert updated is not None
        assert updated.title == "Groceries"
        assert updated.body == "Milk, eggs"

    def test_update_can_set_a_title(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title=None, body="stuff")

        updated = service.update_note(created.id, title="Now titled", title_provided=True)

        assert updated is not None
        assert updated.title == "Now titled"

    def test_update_can_clear_a_title(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title="Groceries", body="Milk")

        updated = service.update_note(created.id, title=None, title_provided=True)

        assert updated is not None
        assert updated.title is None

    def test_update_leaves_title_unchanged_when_not_provided(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title="Groceries", body="Milk")

        updated = service.update_note(created.id, body="Milk, eggs")

        assert updated is not None
        assert updated.title == "Groceries"

    def test_update_rejects_an_overly_long_title(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title=None, body="Milk")

        with pytest.raises(ValueError, match="title"):
            service.update_note(created.id, title="x" * 201, title_provided=True)

    def test_update_rejects_a_blank_body(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title=None, body="Milk")

        with pytest.raises(ValueError, match="body"):
            service.update_note(created.id, body="   ")

    def test_update_rejects_an_overly_long_body(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title=None, body="Milk")

        with pytest.raises(ValueError, match="body"):
            service.update_note(created.id, body="x" * 10_001)

    def test_update_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.update_note(999, body="whatever") is None


class TestDeleteNote:
    def test_delete_removes_an_existing_note(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_note(title=None, body="stuff")

        assert service.delete_note(created.id) is True
        assert service.get_note(created.id) is None

    def test_delete_returns_false_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.delete_note(999) is False


class TestListNotes:
    def test_list_returns_every_note(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_note(title=None, body="a")
        service.create_note(title=None, body="b")

        assert {n.body for n in service.list_notes()} == {"a", "b"}

    def test_list_returns_an_empty_list_when_nothing_is_stored(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.list_notes() == []

    def test_list_forwards_the_search_query_to_the_repository(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_note(title="Grocery list", body="milk")
        service.create_note(title="Meeting notes", body="roadmap")

        results = service.list_notes(query="grocery")

        assert [n.title for n in results] == ["Grocery list"]
