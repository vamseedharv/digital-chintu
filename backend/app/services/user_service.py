"""Business logic for household user profiles (037_User_Profiles):
profile CRUD, username uniqueness, and password hashing on the way in.
Never returns or accepts a raw password hash — only
app/services/user_auth_service.py's `login()` ever calls
`UserRepository.get_password_hash()` directly.
"""

from app.core.security.password_hashing import hash_password
from app.core.validation import validate_password, validate_short_text, validate_username
from app.domain.users import User, UsernameAlreadyExists, UserNotFound
from app.repositories.user_repository import UserRepository
from app.repositories.user_settings_repository import UserSettingsRepository


class UserService:
    def __init__(
        self, repository: UserRepository, settings_repository: UserSettingsRepository
    ) -> None:
        self._repository = repository
        self._settings_repository = settings_repository

    def has_any_users(self) -> bool:
        """Used by the API layer to decide whether `POST /users` is an
        open first-run bootstrap (zero profiles exist yet — someone has
        to be able to create the first one without already being logged
        in) or requires an existing session (see
        app/api/v1/endpoints/users.py's own `create_user_endpoint`)."""
        return self._repository.count() > 0

    def list_users(self) -> list[User]:
        return self._repository.get_all()

    def get_user(self, user_id: int) -> User:
        user = self._repository.get(user_id)
        if user is None:
            raise UserNotFound(f"No user with id {user_id}")
        return user

    def create_user(
        self, *, username: str, password: str, display_name: str, avatar_color: str
    ) -> User:
        validated_username = validate_username(username)
        validated_password = validate_password(password)
        validated_display_name = validate_short_text(display_name, "display_name", max_length=100)
        validated_avatar_color = validate_short_text(avatar_color, "avatar_color", max_length=16)
        if self._repository.get_by_username(validated_username) is not None:
            raise UsernameAlreadyExists(f"Username {validated_username!r} is already taken")
        return self._repository.create(
            username=validated_username,
            password_hash=hash_password(validated_password),
            display_name=validated_display_name,
            avatar_color=validated_avatar_color,
        )

    def update_profile(
        self,
        user_id: int,
        *,
        display_name: str | None = None,
        avatar_color: str | None = None,
        password: str | None = None,
    ) -> User:
        validated_display_name = (
            validate_short_text(display_name, "display_name", max_length=100)
            if display_name is not None
            else None
        )
        validated_avatar_color = (
            validate_short_text(avatar_color, "avatar_color", max_length=16)
            if avatar_color is not None
            else None
        )
        password_hash = hash_password(validate_password(password)) if password is not None else None
        user = self._repository.update(
            user_id,
            display_name=validated_display_name,
            avatar_color=validated_avatar_color,
            password_hash=password_hash,
        )
        if user is None:
            raise UserNotFound(f"No user with id {user_id}")
        return user

    def delete_user(self, user_id: int) -> None:
        deleted = self._repository.delete(user_id)
        if not deleted:
            raise UserNotFound(f"No user with id {user_id}")
        # user_settings has no foreign key to users.id (see UserSettingModel's
        # own docstring) — cleaning up the deleted profile's overrides is
        # this application layer's job, done only after the user row
        # itself is confirmed gone.
        self._settings_repository.delete_all_for_user(user_id)
