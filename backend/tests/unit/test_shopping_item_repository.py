from sqlalchemy.orm import Session

from app.repositories.shopping_item_repository import ShoppingItemRepository


def test_create_then_get_returns_the_stored_item(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    created = repo.create(name="Milk", quantity="2 gallons")

    fetched = repo.get(created.id)
    assert fetched is not None
    assert fetched.name == "Milk"
    assert fetched.quantity == "2 gallons"
    assert fetched.completed is False
    assert fetched.created_at is not None
    assert fetched.updated_at is not None


def test_create_without_a_quantity_stores_none(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    created = repo.create(name="Milk", quantity=None)

    assert repo.get(created.id).quantity is None  # type: ignore[union-attr]


def test_get_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    assert repo.get(999) is None


def test_get_all_returns_an_empty_list_when_nothing_is_stored(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    assert repo.get_all() == []


def test_get_all_orders_unchecked_items_before_checked_ones(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    first = repo.create(name="Milk", quantity=None)
    repo.create(name="Eggs", quantity=None)
    repo.create(name="Bread", quantity=None)
    repo.update(first.id, completed=True)

    items = repo.get_all()

    assert [i.name for i in items] == ["Eggs", "Bread", "Milk"]


def test_update_changes_only_the_provided_fields(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity="2 gallons")

    updated = repo.update(created.id, name="Oat milk")

    assert updated is not None
    assert updated.name == "Oat milk"
    assert updated.quantity == "2 gallons"


def test_update_can_set_quantity_when_provided(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity=None)

    updated = repo.update(created.id, quantity="1 gallon", quantity_provided=True)

    assert updated is not None
    assert updated.quantity == "1 gallon"


def test_update_can_clear_quantity_when_explicitly_provided_as_none(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity="2 gallons")

    updated = repo.update(created.id, quantity=None, quantity_provided=True)

    assert updated is not None
    assert updated.quantity is None


def test_update_leaves_quantity_unchanged_when_not_provided(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity="2 gallons")

    updated = repo.update(created.id, name="Oat milk")

    assert updated is not None
    assert updated.quantity == "2 gallons"


def test_update_can_change_completed(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity=None)

    updated = repo.update(created.id, completed=True)

    assert updated is not None
    assert updated.completed is True


def test_update_returns_none_for_an_unknown_id(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    assert repo.update(999, name="whatever") is None


def test_delete_removes_an_existing_item_and_returns_true(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)
    created = repo.create(name="Milk", quantity=None)

    assert repo.delete(created.id) is True
    assert repo.get(created.id) is None


def test_delete_returns_false_for_an_unknown_id(db_session: Session) -> None:
    repo = ShoppingItemRepository(db_session)

    assert repo.delete(999) is False
