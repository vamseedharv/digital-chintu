import pytest
from cryptography.fernet import Fernet

from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.domain.secrets import EncryptionError

_VALID_KEY = Fernet.generate_key().decode("utf-8")


def test_encrypt_then_decrypt_roundtrips_the_original_plaintext() -> None:
    encryptor = FernetEncryptor(_VALID_KEY)

    ciphertext = encryptor.encrypt("super-secret-api-key")

    assert encryptor.decrypt(ciphertext) == "super-secret-api-key"


def test_encrypt_output_is_not_the_plaintext() -> None:
    encryptor = FernetEncryptor(_VALID_KEY)

    ciphertext = encryptor.encrypt("super-secret-api-key")

    assert ciphertext != "super-secret-api-key"
    assert "super-secret-api-key" not in ciphertext


def test_constructing_with_a_malformed_key_raises_encryption_error() -> None:
    with pytest.raises(EncryptionError, match="Invalid SECRET_ENCRYPTION_KEY"):
        FernetEncryptor("not-a-valid-fernet-key")


def test_decrypting_with_a_different_key_raises_encryption_error() -> None:
    encryptor_a = FernetEncryptor(_VALID_KEY)
    encryptor_b = FernetEncryptor(Fernet.generate_key().decode("utf-8"))
    ciphertext = encryptor_a.encrypt("value")

    with pytest.raises(EncryptionError, match="could not be decrypted"):
        encryptor_b.decrypt(ciphertext)


def test_decrypting_garbage_raises_encryption_error() -> None:
    encryptor = FernetEncryptor(_VALID_KEY)

    with pytest.raises(EncryptionError, match="could not be decrypted"):
        encryptor.decrypt("not-a-real-token")
