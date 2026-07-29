import pytest
from sqlalchemy.orm import Session

from app.domain.push_devices import PushPlatform
from app.repositories.push_device_repository import PushDeviceRepository
from app.services.push_device_service import PushDeviceService


def _service(db_session: Session) -> PushDeviceService:
    return PushDeviceService(PushDeviceRepository(db_session))


class TestRegister:
    def test_register_then_list_returns_the_stored_device(self, db_session: Session) -> None:
        service = _service(db_session)

        service.register("token-1", platform=PushPlatform.IOS)

        devices = service.list_devices()
        assert len(devices) == 1
        assert devices[0].push_token == "token-1"
        assert devices[0].platform is PushPlatform.IOS

    def test_register_strips_surrounding_whitespace(self, db_session: Session) -> None:
        service = _service(db_session)

        service.register("  token-1  ", platform=PushPlatform.IOS)

        assert service.list_devices()[0].push_token == "token-1"

    @pytest.mark.parametrize("token", ["", "   "])
    def test_register_rejects_a_blank_token(self, db_session: Session, token: str) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="push_token"):
            service.register(token, platform=PushPlatform.IOS)

    def test_register_rejects_an_overly_long_token(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="push_token"):
            service.register("t" * 501, platform=PushPlatform.IOS)

    def test_register_twice_upserts_rather_than_duplicating(self, db_session: Session) -> None:
        service = _service(db_session)

        service.register("token-1", platform=PushPlatform.IOS)
        service.register("token-1", platform=PushPlatform.ANDROID)

        devices = service.list_devices()
        assert len(devices) == 1
        assert devices[0].platform is PushPlatform.ANDROID


class TestUnregister:
    def test_unregister_removes_a_registered_device_and_returns_true(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        service.register("token-1", platform=PushPlatform.IOS)

        assert service.unregister("token-1") is True
        assert service.list_devices() == []

    def test_unregister_returns_false_for_an_unknown_token(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.unregister("never-seen") is False


class TestListDevices:
    def test_list_devices_returns_an_empty_list_when_nothing_is_registered(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)

        assert service.list_devices() == []
