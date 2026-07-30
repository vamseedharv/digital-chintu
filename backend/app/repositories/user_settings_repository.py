"""Data access for the user_settings table — plain key/value reads and
writes scoped by user_id, no business rules (validation and
default-resolution live in app/services/user_settings_service.py,
mirroring settings_repository.py's own split for the household-wide
table this one sits alongside)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UserSettingModel


class UserSettingsRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_all_for_user(self, user_id: int) -> dict[str, str]:
        rows = (
            self._db.execute(select(UserSettingModel).where(UserSettingModel.user_id == user_id))
            .scalars()
            .all()
        )
        return {row.key: row.value for row in rows}

    def set(self, user_id: int, key: str, value: str) -> None:
        model = self._db.get(UserSettingModel, (user_id, key))
        if model is None:
            self._db.add(UserSettingModel(user_id=user_id, key=key, value=value))
        else:
            model.value = value
        self._db.commit()

    def delete(self, user_id: int, key: str) -> None:
        """Removes a key's override row entirely, so the household
        default applies again — same "a row's absence is the table's own
        'no override' convention" `SettingsRepository.delete()` already
        established."""
        model = self._db.get(UserSettingModel, (user_id, key))
        if model is not None:
            self._db.delete(model)
            self._db.commit()

    def delete_all_for_user(self, user_id: int) -> None:
        """Called by `UserService.delete_user()` — this table has no
        foreign key to `users.id` (see `UserSettingModel`'s own
        docstring), so cleaning up a deleted user's overrides is this
        application layer's job, not a DB-enforced cascade."""
        rows = (
            self._db.execute(select(UserSettingModel).where(UserSettingModel.user_id == user_id))
            .scalars()
            .all()
        )
        for row in rows:
            self._db.delete(row)
        if rows:
            self._db.commit()
