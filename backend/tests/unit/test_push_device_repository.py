from sqlalchemy.orm import Session

from app.domain.push_devices import PushPlatform
from app.repositories.push_device_repository import PushDeviceRepository


def test_register_then_get_all_returns_the_stored_device(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)

    repo.register("token-1", platform=PushPlatform.IOS)

    devices = repo.get_all()
    assert len(devices) == 1
    assert devices[0].push_token == "token-1"
    assert devices[0].platform is PushPlatform.IOS
    assert devices[0].created_at is not None


def test_register_on_an_existing_token_upserts_platform_not_a_duplicate(
    db_session: Session,
) -> None:
    repo = PushDeviceRepository(db_session)

    repo.register("token-1", platform=PushPlatform.IOS)
    repo.register("token-1", platform=PushPlatform.ANDROID)

    devices = repo.get_all()
    assert len(devices) == 1
    assert devices[0].platform is PushPlatform.ANDROID


def test_register_preserves_created_at_across_a_re_registration(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)

    first = repo.register("token-1", platform=PushPlatform.IOS)
    second = repo.register("token-1", platform=PushPlatform.ANDROID)

    assert first.created_at == second.created_at


def test_get_all_returns_an_empty_list_when_nothing_is_registered(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)

    assert repo.get_all() == []


def test_get_all_returns_multiple_distinct_devices(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)
    repo.register("token-1", platform=PushPlatform.IOS)
    repo.register("token-2", platform=PushPlatform.ANDROID)

    tokens = {device.push_token for device in repo.get_all()}

    assert tokens == {"token-1", "token-2"}


def test_unregister_removes_an_existing_device_and_returns_true(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)
    repo.register("token-1", platform=PushPlatform.IOS)

    unregistered = repo.unregister("token-1")

    assert unregistered is True
    assert repo.get_all() == []


def test_unregister_returns_false_for_an_unknown_token(db_session: Session) -> None:
    repo = PushDeviceRepository(db_session)

    assert repo.unregister("never-seen") is False


def test_writes_are_visible_to_a_second_repository_on_the_same_session(
    db_session: Session,
) -> None:
    PushDeviceRepository(db_session).register("token-1", platform=PushPlatform.IOS)

    devices = PushDeviceRepository(db_session).get_all()
    assert [device.push_token for device in devices] == ["token-1"]
