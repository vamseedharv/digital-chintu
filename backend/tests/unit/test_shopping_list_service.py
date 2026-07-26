import pytest
from sqlalchemy.orm import Session

from app.repositories.shopping_item_repository import ShoppingItemRepository
from app.services.shopping_list_service import ShoppingListService


def _service(db_session: Session) -> ShoppingListService:
    return ShoppingListService(ShoppingItemRepository(db_session))


class TestCreateItem:
    def test_create_then_get_round_trips(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_item(name="Milk", quantity="2 gallons")

        fetched = service.get_item(created.id)
        assert fetched is not None
        assert fetched.name == "Milk"
        assert fetched.quantity == "2 gallons"

    def test_create_without_a_quantity_stores_none(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_item(name="Milk", quantity=None)

        assert created.quantity is None

    def test_create_strips_the_name(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_item(name="  Milk  ", quantity=None)

        assert created.name == "Milk"

    def test_create_treats_a_blank_quantity_as_no_quantity(self, db_session: Session) -> None:
        service = _service(db_session)

        created = service.create_item(name="Milk", quantity="   ")

        assert created.quantity is None

    @pytest.mark.parametrize("name", ["", "   "])
    def test_create_rejects_a_blank_name(self, db_session: Session, name: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="name"):
            service.create_item(name=name, quantity=None)

    def test_create_rejects_an_overly_long_name(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="name"):
            service.create_item(name="x" * 201, quantity=None)

    def test_create_rejects_an_overly_long_quantity(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="quantity"):
            service.create_item(name="Milk", quantity="x" * 51)


class TestUpdateItem:
    def test_update_changes_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity="2 gallons")

        updated = service.update_item(created.id, name="Oat milk")

        assert updated is not None
        assert updated.name == "Oat milk"
        assert updated.quantity == "2 gallons"

    def test_update_can_set_a_quantity(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity=None)

        updated = service.update_item(created.id, quantity="1 gallon", quantity_provided=True)

        assert updated is not None
        assert updated.quantity == "1 gallon"

    def test_update_can_clear_a_quantity(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity="2 gallons")

        updated = service.update_item(created.id, quantity=None, quantity_provided=True)

        assert updated is not None
        assert updated.quantity is None

    def test_update_leaves_quantity_unchanged_when_not_provided(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity="2 gallons")

        updated = service.update_item(created.id, name="Oat milk")

        assert updated is not None
        assert updated.quantity == "2 gallons"

    def test_update_rejects_an_overly_long_quantity(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity=None)

        with pytest.raises(ValueError, match="quantity"):
            service.update_item(created.id, quantity="x" * 51, quantity_provided=True)

    def test_update_can_mark_completed(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity=None)

        updated = service.update_item(created.id, completed=True)

        assert updated is not None
        assert updated.completed is True

    def test_update_returns_none_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.update_item(999, name="whatever") is None


class TestDeleteItem:
    def test_delete_removes_an_existing_item(self, db_session: Session) -> None:
        service = _service(db_session)
        created = service.create_item(name="Milk", quantity=None)

        assert service.delete_item(created.id) is True
        assert service.get_item(created.id) is None

    def test_delete_returns_false_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.delete_item(999) is False


class TestListItems:
    def test_list_returns_every_item(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_item(name="a", quantity=None)
        service.create_item(name="b", quantity=None)

        assert {i.name for i in service.list_items()} == {"a", "b"}

    def test_list_returns_an_empty_list_when_nothing_is_stored(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.list_items() == []
