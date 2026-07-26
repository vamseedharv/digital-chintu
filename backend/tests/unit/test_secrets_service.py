import pytest
from sqlalchemy.orm import Session

from app.domain.secrets import EncryptionError
from app.repositories.secrets_repository import SecretsRepository
from app.services.secrets_service import SecretsService, SecretsUnavailable


class _FakeEncryptor:
    """A trivial reversible "encryption" (a fixed prefix) — enough to
    prove SecretsService delegates correctly without needing real
    Fernet, mirroring app/domain/calendar.py's own fake-provider
    precedent in its own test suite."""

    def __init__(self, *, fail_decrypt: bool = False) -> None:
        self._fail_decrypt = fail_decrypt

    def encrypt(self, plaintext: str) -> str:
        return f"enc:{plaintext}"

    def decrypt(self, ciphertext: str) -> str:
        if self._fail_decrypt:
            raise EncryptionError("boom")
        assert ciphertext.startswith("enc:")
        return ciphertext[len("enc:") :]


def _service(db_session: Session, *, encryptor: _FakeEncryptor | None) -> SecretsService:
    return SecretsService(SecretsRepository(db_session), encryptor)


def test_available_is_false_when_no_encryptor_is_configured(db_session: Session) -> None:
    service = _service(db_session, encryptor=None)

    assert service.available is False


def test_available_is_true_when_an_encryptor_is_configured(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    assert service.available is True


def test_set_secret_raises_when_no_encryptor_is_configured(db_session: Session) -> None:
    service = _service(db_session, encryptor=None)

    with pytest.raises(SecretsUnavailable, match="isn't configured"):
        service.set_secret("weather_api_key", "abc123")


def test_set_then_get_secret_roundtrips_the_plaintext_value(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    service.set_secret("weather_api_key", "abc123")

    assert service.get_secret("weather_api_key") == "abc123"


def test_get_secret_returns_none_when_nothing_is_stored(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    assert service.get_secret("weather_api_key") is None


def test_get_secret_raises_when_a_value_exists_but_no_encryptor_is_configured(
    db_session: Session,
) -> None:
    writer = _service(db_session, encryptor=_FakeEncryptor())
    writer.set_secret("weather_api_key", "abc123")
    reader = _service(db_session, encryptor=None)

    with pytest.raises(SecretsUnavailable, match="isn't configured"):
        reader.get_secret("weather_api_key")


def test_get_secret_raises_when_decryption_fails(db_session: Session) -> None:
    writer = _service(db_session, encryptor=_FakeEncryptor())
    writer.set_secret("weather_api_key", "abc123")
    reader = _service(db_session, encryptor=_FakeEncryptor(fail_decrypt=True))

    with pytest.raises(SecretsUnavailable, match="Failed to decrypt"):
        reader.get_secret("weather_api_key")


def test_set_secret_overwrites_an_existing_value(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())
    service.set_secret("weather_api_key", "first")

    service.set_secret("weather_api_key", "second")

    assert service.get_secret("weather_api_key") == "second"


def test_delete_secret_removes_a_stored_value(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())
    service.set_secret("weather_api_key", "abc123")

    deleted = service.delete_secret("weather_api_key")

    assert deleted is True
    assert service.get_secret("weather_api_key") is None


def test_delete_secret_returns_false_when_nothing_was_stored(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    assert service.delete_secret("weather_api_key") is False


def test_delete_secret_works_even_without_an_encryptor_configured(db_session: Session) -> None:
    writer = _service(db_session, encryptor=_FakeEncryptor())
    writer.set_secret("weather_api_key", "abc123")
    revoker = _service(db_session, encryptor=None)

    assert revoker.delete_secret("weather_api_key") is True


def test_list_secret_names_returns_only_names_never_values(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())
    service.set_secret("weather_api_key", "abc123")
    service.set_secret("spotify_client_secret", "xyz789")

    names = service.list_secret_names()

    assert names == ["spotify_client_secret", "weather_api_key"]
    assert "abc123" not in names
    assert "xyz789" not in names


def test_list_secret_names_works_even_without_an_encryptor_configured(db_session: Session) -> None:
    writer = _service(db_session, encryptor=_FakeEncryptor())
    writer.set_secret("weather_api_key", "abc123")
    reader = _service(db_session, encryptor=None)

    assert reader.list_secret_names() == ["weather_api_key"]


def test_set_secret_rejects_a_blank_name(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    with pytest.raises(ValueError, match="must not be blank"):
        service.set_secret("   ", "abc123")


def test_set_secret_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session, encryptor=_FakeEncryptor())

    with pytest.raises(ValueError, match="must not be blank"):
        service.set_secret("weather_api_key", "   ")
