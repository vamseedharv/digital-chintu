"""Business logic for the shopping list (020_Shopping_List): validates
input before persisting. See docs/features/020_Shopping_List.md.

Deliberately simpler than app/services/todo_service.py: no optional
timezone-aware datetime to validate/normalize (a shopping item has no
due date) — just two short text fields.
"""

from app.core.validation import validate_short_text
from app.domain.shopping import ShoppingItem
from app.repositories.shopping_item_repository import ShoppingItemRepository

_MAX_NAME_LENGTH = 200
_MAX_QUANTITY_LENGTH = 50


class ShoppingListService:
    def __init__(self, repository: ShoppingItemRepository) -> None:
        self._repository = repository

    def create_item(self, *, name: str, quantity: str | None) -> ShoppingItem:
        validated_name = validate_short_text(name, "name", max_length=_MAX_NAME_LENGTH)
        validated_quantity = self._validate_quantity(quantity)
        return self._repository.create(name=validated_name, quantity=validated_quantity)

    def get_item(self, item_id: int) -> ShoppingItem | None:
        return self._repository.get(item_id)

    def list_items(self) -> list[ShoppingItem]:
        return self._repository.get_all()

    def update_item(
        self,
        item_id: int,
        *,
        name: str | None = None,
        quantity: str | None = None,
        quantity_provided: bool = False,
        completed: bool | None = None,
    ) -> ShoppingItem | None:
        validated_name = (
            validate_short_text(name, "name", max_length=_MAX_NAME_LENGTH)
            if name is not None
            else None
        )
        # quantity=None with quantity_provided=True means "clear it" — only
        # a present, non-null value needs the length check below.
        validated_quantity = self._validate_quantity(quantity) if quantity is not None else None
        return self._repository.update(
            item_id,
            name=validated_name,
            quantity=validated_quantity,
            quantity_provided=quantity_provided,
            completed=completed,
        )

    def delete_item(self, item_id: int) -> bool:
        return self._repository.delete(item_id)

    @staticmethod
    def _validate_quantity(quantity: str | None) -> str | None:
        if quantity is None:
            return None
        stripped = quantity.strip()
        if not stripped:
            return None
        if len(stripped) > _MAX_QUANTITY_LENGTH:
            raise ValueError(f"quantity must be {_MAX_QUANTITY_LENGTH} characters or fewer")
        return stripped
