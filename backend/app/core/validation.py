"""Small validation helpers shared across Pydantic models that aren't
otherwise related (env-driven Settings, the settings-domain API schemas) —
kept here instead of duplicated so the same rule can't quietly drift
between them.
"""

import re

_LANGUAGE_TAG_RE = re.compile(r"[a-z]{2,3}(-[A-Z]{2})?")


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
