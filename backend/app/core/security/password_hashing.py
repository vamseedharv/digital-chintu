"""Password hashing for real user accounts (037_User_Profiles) —
stdlib-only (`hashlib.pbkdf2_hmac`), no new dependency. Considered and
rejected: `bcrypt`/`argon2-cffi` — both are reasonable, well-vetted
choices too, but this app's own established preference (see
`036_Backup_Restore`'s use of raw `sqlite3`/`zipfile` over a new
library) is to reach for the stdlib first when it's genuinely
sufficient, and PBKDF2-HMAC-SHA256 at a modern iteration count is: it's
the same primitive family `06_SECURITY.md`'s own "Secrets management"
section already trusts (`cryptography`'s Fernet is AES + HMAC-SHA256),
NIST-approved, and avoids adding a compiled dependency's own
per-platform wheel-availability risk (bcrypt/argon2-cffi both ship
native extensions; a household password hash isn't defending against
the same threat model an OWASP-recommended memory-hard KDF exists for
— high-value, high-volume credential-stuffing targets — so PBKDF2's
comparatively cheaper CPU cost is an acceptable, deliberate trade-off
here, not an oversight).

Iteration count follows OWASP's 2023 password-storage cheat sheet
minimum recommendation for PBKDF2-HMAC-SHA256 (600,000) — high enough to
be genuinely expensive to brute-force, low enough not to make a
household login noticeably slow on Raspberry-Pi-class hardware.
"""

import hashlib
import hmac
import secrets

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 600_000
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Returns `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>` — the
    iteration count and salt travel with the hash (the standard PBKDF2
    storage convention) so a future iteration-count bump doesn't
    invalidate already-stored hashes; `verify_password` reads whatever
    count a given hash was created with, not today's `_ITERATIONS`."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{_ALGORITHM}${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """`False` for a wrong password *or* a malformed/unrecognized
    `stored_hash` — never raises, so a caller can use this directly
    without its own try/except (same fail-soft, don't-leak-why shape
    `AdminAuthService.validate()` already established)."""
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != _ALGORITHM:
        return False
    _, iterations_str, salt_hex, digest_hex = parts
    try:
        iterations = int(iterations_str)
        salt = bytes.fromhex(salt_hex)
        expected_digest = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual_digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    # Constant-time comparison — same reasoning AdminAuthService.login()
    # already established for its own password check: a naive `==`
    # leaks timing information about how many leading bytes matched.
    return hmac.compare_digest(actual_digest, expected_digest)
