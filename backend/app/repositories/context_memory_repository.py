"""Data access for the context_facts table — plain reads/writes/deletes,
no business rules (validation lives in
app/services/context_memory_service.py, mirroring settings_repository.py's
own split)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ContextFactModel
from app.domain.context_memory import ContextFact


def _to_domain(model: ContextFactModel) -> ContextFact:
    return ContextFact(
        key=model.key,
        value=model.value,
        source=model.source,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class ContextMemoryRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, key: str) -> ContextFact | None:
        model = self._db.get(ContextFactModel, key)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[ContextFact]:
        rows = (
            self._db.execute(select(ContextFactModel).order_by(ContextFactModel.key))
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def set(self, key: str, value: str, *, source: str | None) -> ContextFact:
        model = self._db.get(ContextFactModel, key)
        if model is None:
            model = ContextFactModel(key=key, value=value, source=source)
            self._db.add(model)
        else:
            model.value = value
            model.source = source
        self._db.commit()
        return _to_domain(model)

    def delete(self, key: str) -> bool:
        model = self._db.get(ContextFactModel, key)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def clear_all(self) -> int:
        rows = self._db.execute(select(ContextFactModel)).scalars().all()
        count = len(rows)
        for row in rows:
            self._db.delete(row)
        self._db.commit()
        return count
