"""Domain-level concepts for household user profiles (037_User_Profiles)
— framework-independent, no SQLAlchemy/FastAPI/hashlib coupling of its
own (password hashing lives in app/core/security/password_hashing.py;
persistence in app/repositories/user_repository.py).
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class User:
    """A single household member's profile. Deliberately no
    `password_hash` field here — the domain type returned to callers
    (API responses, `UserAuthService.validate()`) never carries it, the
    same "never round-trip a secret through the plain domain object"
    discipline `app/domain/secrets.py`'s own `Encryptor` protocol
    already established for API keys. The password hash only ever
    exists in memory around `app/core/security/password_hashing.py`'s
    own hash/verify calls and the DB row itself
    (`app/db/models.py`'s `UserModel`)."""

    id: int
    username: str
    display_name: str
    avatar_color: str
    created_at: datetime


class UserNotFound(Exception):
    """No user exists with the given id/username."""


class UsernameAlreadyExists(Exception):
    """Raised by `UserService.create_user()` when the chosen username is
    already taken — usernames are unique, case-sensitive (matching
    SQLite's own default `TEXT` collation, the same convention every
    other natural-key table in this app — `settings.key`,
    `secrets.name` — already uses)."""


class InvalidUserCredentials(Exception):
    """Raised by `UserAuthService.login()` for either an unknown
    username or a wrong password — the same message either way, so a
    caller can't learn which one was true (a username-enumeration
    defense, the same "identical failure regardless of cause" principle
    `AdminAuthService`'s own docstring already established for admin
    login)."""
