"""Login/logout/session-validation for real household user accounts
(037_User_Profiles). Session bookkeeping is the shared
`app/core/sessions.py`'s `InMemorySessionStore` — the same mechanism
`AdminAuthService` uses, so this app has one session implementation, not
two (see that service's own docstring). Unlike `AdminAuthService`,
this class needs a database session to look up credentials, so it's
constructed fresh per-request (see app/api/v1/deps.py's
`get_user_auth_service`) around the one long-lived, app.state-held
session store — the same "per-request service + shared singleton"
split `017_Reminders`'s `ReminderService`/`AlarmRuntime` scheduler
already established for a different reason.
"""

from app.core.security.password_hashing import verify_password
from app.core.sessions import InMemorySessionStore
from app.domain.users import InvalidUserCredentials, User
from app.repositories.user_repository import UserRepository


class UserAuthService:
    def __init__(self, repository: UserRepository, sessions: InMemorySessionStore[int]) -> None:
        self._repository = repository
        self._sessions = sessions

    def login(self, username: str, password: str) -> tuple[str, User]:
        """Returns `(session_id, user)` on success. Raises
        `InvalidUserCredentials` for either an unknown username or a
        wrong password — the same message either way (see that
        exception's own docstring for why: a username-enumeration
        defense)."""
        stored_hash = self._repository.get_password_hash(username)
        if stored_hash is None or not verify_password(password, stored_hash):
            raise InvalidUserCredentials("Incorrect username or password")
        user = self._repository.get_by_username(username)
        assert user is not None  # get_password_hash() just confirmed this row exists
        session_id = self._sessions.create(user.id)
        return session_id, user

    def logout(self, session_id: str) -> None:
        self._sessions.destroy(session_id)

    def get_current_user(self, session_id: str | None) -> User | None:
        """`None` for a missing, unknown, or expired session — or for a
        session whose user was deleted after it was issued (re-resolved
        fresh from the repository on every call, rather than trusting a
        cached `User` in the session payload, so a profile edit or
        deletion takes effect on the very next request)."""
        user_id = self._sessions.get(session_id)
        if user_id is None:
            return None
        return self._repository.get(user_id)
