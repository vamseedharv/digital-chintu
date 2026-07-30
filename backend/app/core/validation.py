"""Small validation helpers shared across Pydantic models that aren't
otherwise related (env-driven Settings, the settings-domain API schemas) —
kept here instead of duplicated so the same rule can't quietly drift
between them.
"""

import re

_LANGUAGE_TAG_RE = re.compile(r"[a-z]{2,3}(-[A-Z]{2})?")
_USERNAME_RE = re.compile(r"[a-zA-Z0-9_-]{3,64}")


def validate_short_text(value: str, field_name: str, *, max_length: int = 64) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be blank")
    if len(stripped) > max_length:
        raise ValueError(f"{field_name} must be {max_length} characters or fewer")
    return stripped


def validate_language_tag(value: str, field_name: str = "value") -> str:
    """A BCP-47-style tag, e.g. 'en' or 'en-US' — shared by the env-driven
    `Settings.default_language` (app/core/config.py) and its DB-overridable
    counterpart (app/api/v1/endpoints/settings.py), see 031_Voice_Settings.md."""
    if not _LANGUAGE_TAG_RE.fullmatch(value):
        raise ValueError(f"{field_name} must be a BCP-47-style tag, e.g. 'en' or 'en-US'")
    return value


def validate_username(value: str) -> str:
    """3-64 characters, letters/digits/underscore/hyphen only
    (037_User_Profiles) — a login identifier, not a free-text display
    name (see `validate_short_text`, used for `display_name` instead),
    so it's kept to a safe, URL/cookie-friendly character set rather
    than accepting arbitrary text."""
    if not _USERNAME_RE.fullmatch(value):
        raise ValueError(
            "username must be 3-64 characters: letters, digits, underscore, or hyphen only"
        )
    return value


def validate_password(value: str, field_name: str = "password") -> str:
    """8-200 characters (037_User_Profiles) — a floor high enough to rule
    out trivially-guessable passwords without imposing composition rules
    (no forced digit/symbol) research increasingly shows don't actually
    improve real-world password strength. The upper bound matches
    `admin_password`'s own `max_length=200` (app/core/config.py) — a
    sanity limit, not a security control."""
    if len(value) < 8:
        raise ValueError(f"{field_name} must be at least 8 characters")
    if len(value) > 200:
        raise ValueError(f"{field_name} must be 200 characters or fewer")
    return value
