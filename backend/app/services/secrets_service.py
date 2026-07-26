"""Business logic for the secrets-management subsystem (groundwork for
Phase 5 integrations — see docs/architecture/06_SECURITY.md's "Secrets
management" section). Stores an arbitrary, caller-chosen secret name/
value pair with the value encrypted at rest via an injected `Encryptor`,
and turns "no encryption key configured" or "the configured key can't
decrypt this value" into a single `SecretsUnavailable` a caller can catch
and react to however fits its own context — mirrors
app/services/search_service.py's `SearchUnavailable`/
app/services/calendar_service.py's `CalendarUnavailable` shape.

Deliberately never returns a decrypted value over any REST API (see
app/api/v1/endpoints/secrets.py/weather.py) — `get_secret()` is for
trusted server-side callers only (e.g. app/services/weather_service.py
reading its own configured API key), the same "internal service, not a
REST round-trip" boundary a real secrets manager draws.
"""

from app.core.validation import validate_short_text
from app.domain.secrets import EncryptionError, Encryptor
from app.repositories.secrets_repository import SecretsRepository

_MAX_NAME_LENGTH = 128
_MAX_VALUE_LENGTH = 2000


class SecretsUnavailable(Exception):
    """No encryption key is configured, or the configured key can't
    decrypt an existing value. Always fails soft — never raised past
    this module without being deliberately caught by a caller."""


class SecretsService:
    def __init__(self, repository: SecretsRepository, encryptor: Encryptor | None) -> None:
        self._repository = repository
        self._encryptor = encryptor

    @property
    def available(self) -> bool:
        """Whether encryption is *configured* — not a per-secret check.
        Mirrors `SearchService.available`'s "status without probing the
        real thing" precedent."""
        return self._encryptor is not None

    def set_secret(self, name: str, value: str) -> None:
        validated_name = validate_short_text(name, "name", max_length=_MAX_NAME_LENGTH)
        validated_value = validate_short_text(value, "value", max_length=_MAX_VALUE_LENGTH)
        if self._encryptor is None:
            raise SecretsUnavailable(
                "Secret storage isn't configured — set SECRET_ENCRYPTION_KEY."
            )
        try:
            ciphertext = self._encryptor.encrypt(validated_value)
        except EncryptionError as exc:
            raise SecretsUnavailable(f"Failed to encrypt secret: {exc}") from exc
        self._repository.set(validated_name, ciphertext)

    def get_secret(self, name: str) -> str | None:
        """`None` means "no secret stored under this name" — a
        `SecretsUnavailable` means "one *is* stored but can't be
        decrypted right now" (no key configured, or the wrong one).
        Callers (e.g. WeatherService) typically treat both the same way
        — "not configured" — but the distinction is preserved here for
        callers that care."""
        ciphertext = self._repository.get(name)
        if ciphertext is None:
            return None
        if self._encryptor is None:
            raise SecretsUnavailable(
                "Secret storage isn't configured — set SECRET_ENCRYPTION_KEY."
            )
        try:
            return self._encryptor.decrypt(ciphertext)
        except EncryptionError as exc:
            raise SecretsUnavailable(f"Failed to decrypt secret: {exc}") from exc

    def delete_secret(self, name: str) -> bool:
        """Always allowed, even with no encryption key configured —
        revoking a secret needs no decryption, mirroring
        app/services/context_memory_service.py's `forget()`."""
        return self._repository.delete(name)

    def list_secret_names(self) -> list[str]:
        """Names only, never values — see this module's own docstring
        and docs/architecture/06_SECURITY.md's inspectability principle."""
        return self._repository.list_names()
