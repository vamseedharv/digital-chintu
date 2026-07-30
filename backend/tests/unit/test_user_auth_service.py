from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.sessions import InMemorySessionStore
from app.domain.users import InvalidUserCredentials
from app.repositories.user_repository import UserRepository
from app.repositories.user_settings_repository import UserSettingsRepository
from app.services.user_auth_service import UserAuthService
from app.services.user_service import UserService


class _FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


def _create_user(db_session: Session, username: str = "alice") -> int:
    service = UserService(UserRepository(db_session), UserSettingsRepository(db_session))
    user = service.create_user(
        username=username, password="hunter22", display_name="Alice", avatar_color="#ff0000"
    )
    return user.id


def _auth_service(
    db_session: Session,
    *,
    ttl_seconds: float = 60,
    clock: Callable[[], datetime] | None = None,
) -> UserAuthService:
    sessions: InMemorySessionStore[int] = (
        InMemorySessionStore(ttl_seconds=ttl_seconds, clock=clock)
        if clock is not None
        else InMemorySessionStore(ttl_seconds=ttl_seconds)
    )
    return UserAuthService(UserRepository(db_session), sessions)


class TestLogin:
    def test_a_correct_username_and_password_returns_a_session_and_the_user(
        self, db_session: Session
    ) -> None:
        _create_user(db_session)
        service = _auth_service(db_session)

        session_id, user = service.login("alice", "hunter22")

        assert isinstance(session_id, str) and session_id
        assert user.username == "alice"

    def test_an_unknown_username_raises_invalid_user_credentials(self, db_session: Session) -> None:
        service = _auth_service(db_session)

        with pytest.raises(InvalidUserCredentials):
            service.login("nobody", "anything")

    def test_the_wrong_password_raises_invalid_user_credentials(self, db_session: Session) -> None:
        _create_user(db_session)
        service = _auth_service(db_session)

        with pytest.raises(InvalidUserCredentials):
            service.login("alice", "wrong")

    def test_unknown_username_and_wrong_password_raise_the_same_message(
        self, db_session: Session
    ) -> None:
        _create_user(db_session)
        service = _auth_service(db_session)

        unknown_message = ""
        wrong_password_message = ""
        try:
            service.login("nobody", "anything")
        except InvalidUserCredentials as exc:
            unknown_message = str(exc)
        try:
            service.login("alice", "wrong")
        except InvalidUserCredentials as exc:
            wrong_password_message = str(exc)

        assert unknown_message == wrong_password_message


class TestGetCurrentUser:
    def test_a_valid_session_resolves_to_the_logged_in_user(self, db_session: Session) -> None:
        _create_user(db_session)
        service = _auth_service(db_session)
        session_id, _ = service.login("alice", "hunter22")

        current = service.get_current_user(session_id)

        assert current is not None
        assert current.username == "alice"

    def test_none_for_an_unknown_session(self, db_session: Session) -> None:
        service = _auth_service(db_session)

        assert service.get_current_user("never-issued") is None

    def test_none_for_none(self, db_session: Session) -> None:
        service = _auth_service(db_session)

        assert service.get_current_user(None) is None

    def test_none_once_the_user_has_been_deleted(self, db_session: Session) -> None:
        user_id = _create_user(db_session)
        service = _auth_service(db_session)
        session_id, _ = service.login("alice", "hunter22")
        UserRepository(db_session).delete(user_id)

        assert service.get_current_user(session_id) is None


class TestLogout:
    def test_a_logged_out_session_no_longer_resolves(self, db_session: Session) -> None:
        _create_user(db_session)
        service = _auth_service(db_session)
        session_id, _ = service.login("alice", "hunter22")

        service.logout(session_id)

        assert service.get_current_user(session_id) is None

    def test_logging_out_an_unknown_session_does_not_raise(self, db_session: Session) -> None:
        service = _auth_service(db_session)

        service.logout("never-issued")


class TestSlidingExpiry:
    def test_a_session_expires_after_ttl_seconds_of_inactivity(self, db_session: Session) -> None:
        _create_user(db_session)
        clock = _FakeClock()
        service = _auth_service(db_session, ttl_seconds=60, clock=clock)
        session_id, _ = service.login("alice", "hunter22")

        clock.advance(61)

        assert service.get_current_user(session_id) is None
