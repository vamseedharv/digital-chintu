"""Fernet-based (AES-128-CBC + HMAC-SHA256, authenticated symmetric
encryption) at-rest encryption for the secrets-management subsystem —
the only module in this app that imports `cryptography`. See
docs/architecture/06_SECURITY.md's "Secrets management" section for why
a single symmetric key from an env var was chosen over an OS keyring
(unavailable/inconsistent on headless Linux/Docker — this app's primary
deployment targets, see docs/Foundation and the Raspberry-Pi-first
posture elsewhere in this repo) or a full external vault (operational
overhead disproportionate to a single-tenant, self-hosted app).

The key itself (`SECRET_ENCRYPTION_KEY`) never lives in this module — it's
read once from `app.core.config.Settings` and passed in at construction,
the same "adapter takes its config, doesn't reach for it itself"
discipline every other app/core/*/ adapter in this repo already follows
(e.g. `SearxngSearchProvider`'s `base_url`).
"""

from cryptography.fernet import Fernet, InvalidToken

from app.domain.secrets import EncryptionError


class FernetEncryptor:
    """Implements `app.domain.secrets.Encryptor`. Construction fails fast
    (raises `EncryptionError`, not a raw `cryptography` exception) if
    `key` isn't a valid Fernet key — the same "translate the third-party
    exception at the boundary" discipline `encrypt`/`decrypt` below also
    follow."""

    def __init__(self, key: str) -> None:
        try:
            self._fernet = Fernet(key.encode("utf-8"))
        except (ValueError, TypeError) as exc:
            raise EncryptionError(f"Invalid SECRET_ENCRYPTION_KEY: {exc}") from exc

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise EncryptionError(
                "Ciphertext could not be decrypted with the configured key"
            ) from exc
