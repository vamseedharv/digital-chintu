"""Data access for the users table — plain reads/writes/deletes, no
business rules (uniqueness checks, password hashing/verification live in
app/services/user_service.py / app/services/user_auth_service.py,
mirroring settings_repository.py's own split).
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import UserModel
from app.domain.users import User


def _to_domain(model: UserModel) -> User:
    # Deliberately never includes password_hash — see app/domain/users.py's
    # own docstring for why the domain type stays credential-free.
    return User(
        id=model.id,
        username=model.username,
        display_name=model.display_name,
        avatar_color=model.avatar_color,
        created_at=model.created_at,
    )


class UserRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def count(self) -> int:
        return self._db.execute(select(func.count()).select_from(UserModel)).scalar_one()

    def create(
        self, *, username: str, password_hash: str, display_name: str, avatar_color: str
    ) -> User:
        model = UserModel(
            username=username,
            password_hash=password_hash,
            display_name=display_name,
            avatar_color=avatar_color,
        )
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, user_id: int) -> User | None:
        model = self._db.get(UserModel, user_id)
        return _to_domain(model) if model is not None else None

    def get_by_username(self, username: str) -> User | None:
        model = self._db.execute(
            select(UserModel).where(UserModel.username == username)
        ).scalar_one_or_none()
        return _to_domain(model) if model is not None else None

    def get_password_hash(self, username: str) -> str | None:
        """The one place in this repository that touches the credential
        column — used only by `UserAuthService.login()`. Every other
        method above deliberately returns the credential-free `User`
        domain type instead."""
        model = self._db.execute(
            select(UserModel).where(UserModel.username == username)
        ).scalar_one_or_none()
        return model.password_hash if model is not None else None

    def get_all(self) -> list[User]:
        rows = self._db.execute(select(UserModel).order_by(UserModel.created_at)).scalars().all()
        return [_to_domain(row) for row in rows]

    def update(
        self,
        user_id: int,
        *,
        display_name: str | None = None,
        avatar_color: str | None = None,
        password_hash: str | None = None,
    ) -> User | None:
        model = self._db.get(UserModel, user_id)
        if model is None:
            return None
        if display_name is not None:
            model.display_name = display_name
        if avatar_color is not None:
            model.avatar_color = avatar_color
        if password_hash is not None:
            model.password_hash = password_hash
        self._db.commit()
        return _to_domain(model)

    def delete(self, user_id: int) -> bool:
        model = self._db.get(UserModel, user_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True
