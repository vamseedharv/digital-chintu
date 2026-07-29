from datetime import UTC, datetime, timedelta

import pytest

from app.domain.admin_auth import AdminAuthUnavailable, InvalidAdminCredentials
from app.services.admin_auth_service import AdminAuthService


class _FakeClock:
    """Injectable clock so expiry tests never need a real `sleep()`."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


class TestAvailable:
    def test_is_false_when_no_password_is_configured(self) -> None:
        service = AdminAuthService(None, session_ttl_seconds=60)

        assert service.available is False

    def test_is_true_when_a_password_is_configured(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        assert service.available is True


class TestLogin:
    def test_raises_admin_auth_unavailable_when_no_password_is_configured(self) -> None:
        service = AdminAuthService(None, session_ttl_seconds=60)

        with pytest.raises(AdminAuthUnavailable):
            service.login("anything")

    def test_raises_invalid_admin_credentials_for_the_wrong_password(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        with pytest.raises(InvalidAdminCredentials):
            service.login("wrong")

    def test_a_correct_password_returns_a_session_id_that_validates(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        session_id = service.login("hunter2")

        assert service.validate(session_id) is True

    def test_two_logins_return_different_session_ids(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        first = service.login("hunter2")
        second = service.login("hunter2")

        assert first != second


class TestValidate:
    def test_an_unknown_session_id_does_not_validate(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        assert service.validate("never-issued") is False

    def test_none_does_not_validate(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        assert service.validate(None) is False

    def test_never_raises_even_when_unavailable(self) -> None:
        service = AdminAuthService(None, session_ttl_seconds=60)

        assert service.validate("anything") is False


class TestLogout:
    def test_a_logged_out_session_no_longer_validates(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)
        session_id = service.login("hunter2")

        service.logout(session_id)

        assert service.validate(session_id) is False

    def test_logging_out_an_unknown_session_does_not_raise(self) -> None:
        service = AdminAuthService("hunter2", session_ttl_seconds=60)

        service.logout("never-issued")


class TestSlidingExpiry:
    def test_a_session_expires_after_ttl_seconds_of_inactivity(self) -> None:
        clock = _FakeClock()
        service = AdminAuthService("hunter2", session_ttl_seconds=60, clock=clock)
        session_id = service.login("hunter2")

        clock.advance(61)

        assert service.validate(session_id) is False

    def test_a_session_survives_validation_within_the_ttl_window(self) -> None:
        clock = _FakeClock()
        service = AdminAuthService("hunter2", session_ttl_seconds=60, clock=clock)
        session_id = service.login("hunter2")

        clock.advance(59)

        assert service.validate(session_id) is True

    def test_validating_before_expiry_resets_the_ttl_window(self) -> None:
        clock = _FakeClock()
        service = AdminAuthService("hunter2", session_ttl_seconds=60, clock=clock)
        session_id = service.login("hunter2")

        clock.advance(59)
        assert service.validate(session_id) is True
        clock.advance(59)

        assert service.validate(session_id) is True

    def test_expiring_one_session_does_not_affect_another(self) -> None:
        clock = _FakeClock()
        service = AdminAuthService("hunter2", session_ttl_seconds=60, clock=clock)
        stale = service.login("hunter2")
        clock.advance(30)
        fresh = service.login("hunter2")
        clock.advance(31)

        assert service.validate(stale) is False
        assert service.validate(fresh) is True
