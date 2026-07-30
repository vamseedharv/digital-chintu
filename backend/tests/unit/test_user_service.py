import pytest
from sqlalchemy.orm import Session

from app.core.security.password_hashing import verify_password
from app.domain.users import UsernameAlreadyExists, UserNotFound
from app.repositories.user_repository import UserRepository
from app.repositories.user_settings_repository import UserSettingsRepository
from app.services.user_service import UserService


def _service(db_session: Session) -> UserService:
    return UserService(UserRepository(db_session), UserSettingsRepository(db_session))


def _create(service: UserService, username: str = "alice") -> int:
    user = service.create_user(
        username=username, password="hunter22", display_name="Alice", avatar_color="#ff0000"
    )
    return user.id


class TestHasAnyUsers:
    def test_false_when_no_profiles_exist(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.has_any_users() is False

    def test_true_once_a_profile_exists(self, db_session: Session) -> None:
        service = _service(db_session)
        _create(service)

        assert service.has_any_users() is True


class TestCreateUser:
    def test_returns_a_user_with_no_password_hash_field(self, db_session: Session) -> None:
        service = _service(db_session)

        user = service.create_user(
            username="alice", password="hunter22", display_name="Alice", avatar_color="#ff0000"
        )

        assert user.username == "alice"
        assert user.display_name == "Alice"
        assert user.avatar_color == "#ff0000"
        assert not hasattr(user, "password_hash")

    def test_the_password_is_stored_hashed_not_plaintext(self, db_session: Session) -> None:
        service = _service(db_session)
        service.create_user(
            username="alice", password="hunter22", display_name="Alice", avatar_color="#ff0000"
        )

        stored_hash = UserRepository(db_session).get_password_hash("alice")

        assert stored_hash is not None
        assert stored_hash != "hunter22"
        assert verify_password("hunter22", stored_hash) is True

    def test_a_duplicate_username_raises(self, db_session: Session) -> None:
        service = _service(db_session)
        _create(service, "alice")

        with pytest.raises(UsernameAlreadyExists):
            _create(service, "alice")

    def test_rejects_a_username_that_is_too_short(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="username"):
            service.create_user(
                username="ab", password="hunter22", display_name="A", avatar_color="#fff"
            )

    def test_rejects_a_username_with_invalid_characters(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="username"):
            service.create_user(
                username="alice!", password="hunter22", display_name="A", avatar_color="#fff"
            )

    def test_rejects_a_password_that_is_too_short(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="password"):
            service.create_user(
                username="alice", password="short", display_name="A", avatar_color="#fff"
            )

    def test_rejects_a_blank_display_name(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="display_name"):
            service.create_user(
                username="alice", password="hunter22", display_name="  ", avatar_color="#fff"
            )


class TestListUsers:
    def test_returns_every_created_profile(self, db_session: Session) -> None:
        service = _service(db_session)
        _create(service, "alice")
        _create(service, "bob")

        users = service.list_users()

        assert {u.username for u in users} == {"alice", "bob"}


class TestGetUser:
    def test_returns_the_matching_user(self, db_session: Session) -> None:
        service = _service(db_session)
        user_id = _create(service)

        assert service.get_user(user_id).username == "alice"

    def test_raises_user_not_found_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(UserNotFound):
            service.get_user(999)


class TestUpdateProfile:
    def test_updates_only_the_provided_fields(self, db_session: Session) -> None:
        service = _service(db_session)
        user_id = _create(service)

        updated = service.update_profile(user_id, display_name="Ali")

        assert updated.display_name == "Ali"
        assert updated.avatar_color == "#ff0000"

    def test_updating_the_password_changes_the_stored_hash(self, db_session: Session) -> None:
        service = _service(db_session)
        user_id = _create(service)

        service.update_profile(user_id, password="newpassword123")

        stored_hash = UserRepository(db_session).get_password_hash("alice")
        assert stored_hash is not None
        assert verify_password("newpassword123", stored_hash) is True
        assert verify_password("hunter22", stored_hash) is False

    def test_raises_user_not_found_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(UserNotFound):
            service.update_profile(999, display_name="Nobody")


class TestDeleteUser:
    def test_removes_the_user(self, db_session: Session) -> None:
        service = _service(db_session)
        user_id = _create(service)

        service.delete_user(user_id)

        with pytest.raises(UserNotFound):
            service.get_user(user_id)

    def test_also_removes_the_users_settings_overrides(self, db_session: Session) -> None:
        service = _service(db_session)
        user_id = _create(service)
        settings_repository = UserSettingsRepository(db_session)
        settings_repository.set(user_id, "theme", "dark")

        service.delete_user(user_id)

        assert settings_repository.get_all_for_user(user_id) == {}

    def test_raises_user_not_found_for_an_unknown_id(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(UserNotFound):
            service.delete_user(999)
