"""Domain-level concepts for the secrets-management subsystem — framework-
independent, no cryptography/SQLAlchemy/Pydantic coupling. See
docs/architecture/06_SECURITY.md's "Secrets management" section and
BACKLOG.md's "Decide a secrets-management story before Phase 5" item,
which this module resolves.

A secret's *name* is an arbitrary, caller-chosen string (mirroring
app/domain/context_memory.py's `ContextFact.key`), not a fixed enum like
`SettingKey` — any Phase 5+ feature can store a new secret under a new
name without a code change here. What makes this genuinely different
from a Setting or a ContextFact is that the *value* is encrypted at rest
and never returned by any REST API in plaintext — see
app/services/secrets_service.py's own docstring for the full contract.
"""

from typing import Protocol


class EncryptionError(Exception):
    """Raised by an `Encryptor` implementation when encryption/decryption
    fails for any reason (no key configured, a malformed key, or an
    existing ciphertext that can't be decrypted with the configured key —
    wrong/rotated key, corrupted data). Caught by
    app/services/secrets_service.py, translated into `SecretsUnavailable`
    — never expected to escape this module."""


class Encryptor(Protocol):
    """A pluggable at-rest encryption backend — the interface
    app/services/secrets_service.py depends on, so tests can inject a
    fake instead of exercising real Fernet encryption. The only real
    implementation today is app/core/secrets/fernet_encryptor.py's
    `FernetEncryptor`."""

    def encrypt(self, plaintext: str) -> str: ...
    def decrypt(self, ciphertext: str) -> str: ...
