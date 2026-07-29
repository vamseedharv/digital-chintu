"""Domain-level concepts for the admin panel's own minimal, single-
shared-credential session gate (048_Admin_Panel) — framework-independent,
no FastAPI/cookie coupling. See docs/features/048_Admin_Panel.md's own
"Auth scope decision" for why this is a lightweight admin-surface gate,
not the repo-wide, multi-user authentication system 037_User_Profiles
will eventually be.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AdminSession:
    session_id: str
    expires_at: datetime


class AdminAuthUnavailable(Exception):
    """No admin password is configured (`ADMIN_PASSWORD` unset) — the
    admin surface is entirely disabled, the same fail-soft posture every
    other optional feature in this app has."""


class InvalidAdminCredentials(Exception):
    """The supplied password did not match the configured admin
    password."""
