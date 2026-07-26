"""Data access for the shopping_items table — plain reads/writes/deletes,
no business rules (validation lives in
app/services/shopping_list_service.py, mirroring
todo_repository.py's/reminder_repository.py's own split).

Same SQLite naive-round-trip wrinkle as every other `DateTime` column in
this app (see reminder_repository.py's module docstring for the full
explanation) — `_ensure_utc` re-attaches UTC tzinfo on every read.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ShoppingItemModel
from app.domain.shopping import ShoppingItem


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _to_domain(model: ShoppingItemModel) -> ShoppingItem:
    return ShoppingItem(
        id=model.id,
        name=model.name,
        quantity=model.quantity,
        completed=model.completed,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


class ShoppingItemRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, *, name: str, quantity: str | None) -> ShoppingItem:
        model = ShoppingItemModel(name=name, quantity=quantity)
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, item_id: int) -> ShoppingItem | None:
        model = self._db.get(ShoppingItemModel, item_id)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[ShoppingItem]:
        # Unchecked items lead the list, checked ones trail in the order
        # they were added — the common shopping-list UX of "what's left
        # to buy" staying together at the top, distinct from `todos`'
        # due_at ordering (a shopping item has no natural due date).
        rows = (
            self._db.execute(
                select(ShoppingItemModel).order_by(
                    ShoppingItemModel.completed, ShoppingItemModel.id
                )
            )
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def update(
        self,
        item_id: int,
        *,
        name: str | None = None,
        quantity: str | None = None,
        quantity_provided: bool = False,
        completed: bool | None = None,
    ) -> ShoppingItem | None:
        model = self._db.get(ShoppingItemModel, item_id)
        if model is None:
            return None
        if name is not None:
            model.name = name
        # quantity is clearable ("no longer need to specify how much"),
        # same due_at_provided distinction todo_repository.py's update()
        # uses, for the same reason: `quantity=None` is ambiguous between
        # "clear it" and "field omitted" without a separate flag.
        if quantity_provided:
            model.quantity = quantity
        if completed is not None:
            model.completed = completed
        self._db.commit()
        return _to_domain(model)

    def delete(self, item_id: int) -> bool:
        model = self._db.get(ShoppingItemModel, item_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True
