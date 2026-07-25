import pytest
from sqlalchemy.orm import Session

from app.repositories.context_memory_repository import ContextMemoryRepository
from app.services.context_memory_service import ContextMemoryService


def _service(db_session: Session) -> ContextMemoryService:
    return ContextMemoryService(ContextMemoryRepository(db_session))


class TestRemember:
    def test_remember_then_recall_returns_the_stored_fact(self, db_session: Session) -> None:
        service = _service(db_session)

        service.remember("favorite_team", "Warriors", source="intent:favorite_team")

        fact = service.recall("favorite_team")
        assert fact is not None
        assert fact.value == "Warriors"
        assert fact.source == "intent:favorite_team"

    def test_remember_without_a_source_defaults_to_none(self, db_session: Session) -> None:
        service = _service(db_session)

        service.remember("favorite_team", "Warriors")

        assert service.recall("favorite_team").source is None  # type: ignore[union-attr]

    def test_remember_strips_surrounding_whitespace(self, db_session: Session) -> None:
        service = _service(db_session)

        service.remember("  favorite_team  ", "  Warriors  ")

        fact = service.recall("favorite_team")
        assert fact is not None
        assert fact.value == "Warriors"

    @pytest.mark.parametrize("key", ["", "   "])
    def test_remember_rejects_a_blank_key(self, db_session: Session, key: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="key"):
            service.remember(key, "Warriors")

    @pytest.mark.parametrize("value", ["", "   "])
    def test_remember_rejects_a_blank_value(self, db_session: Session, value: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="value"):
            service.remember("favorite_team", value)

    def test_remember_rejects_an_overly_long_key(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="key"):
            service.remember("k" * 129, "Warriors")

    def test_remember_rejects_an_overly_long_value(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="value"):
            service.remember("favorite_team", "v" * 1001)

    def test_remember_rejects_an_overly_long_source(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="source"):
            service.remember("favorite_team", "Warriors", source="s" * 65)

    def test_remember_twice_overwrites_the_earlier_fact(self, db_session: Session) -> None:
        service = _service(db_session)

        service.remember("favorite_team", "Warriors")
        service.remember("favorite_team", "Celtics")

        assert service.recall("favorite_team").value == "Celtics"  # type: ignore[union-attr]


class TestRecall:
    def test_recall_returns_none_for_an_unknown_key(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.recall("never-seen") is None

    def test_recall_all_returns_every_remembered_fact(self, db_session: Session) -> None:
        service = _service(db_session)
        service.remember("favorite_team", "Warriors")
        service.remember("favorite_color", "blue")

        keys = {fact.key for fact in service.recall_all()}

        assert keys == {"favorite_team", "favorite_color"}

    def test_recall_all_returns_an_empty_list_when_nothing_is_remembered(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)

        assert service.recall_all() == []


class TestForget:
    def test_forget_removes_a_remembered_fact_and_returns_true(self, db_session: Session) -> None:
        service = _service(db_session)
        service.remember("favorite_team", "Warriors")

        assert service.forget("favorite_team") is True
        assert service.recall("favorite_team") is None

    def test_forget_returns_false_for_an_unknown_key(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.forget("never-seen") is False

    def test_forget_all_removes_every_fact_and_returns_the_count(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        service.remember("favorite_team", "Warriors")
        service.remember("favorite_color", "blue")

        assert service.forget_all() == 2
        assert service.recall_all() == []

    def test_forget_all_returns_zero_when_nothing_is_remembered(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)

        assert service.forget_all() == 0
