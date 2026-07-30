"""Household user profile CRUD and per-profile settings overrides
(037_User_Profiles). `GET /users` is deliberately public (unauthenticated)
— it's the profile-switcher UI's own "who can I log in as" list (id,
username, display_name, avatar_color only, never a password hash),
the same household-trusted-network posture every other list endpoint in
this app already has (Reminders, Todos, etc. are all unauthenticated
too). Every other route here requires a valid session and only ever
acts on the *caller's own* profile (`/users/me`, not `/users/{id}`) —
this app has no cross-user permission model (any household member
managing another's profile), by design; see
docs/features/037_User_Profiles.md's own "Scope decision".
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import (
    get_current_user_optional,
    get_user_service,
    get_user_settings_service,
    require_user_session,
)
from app.api.v1.endpoints.auth import UserResponse, to_user_response
from app.core.config import Theme
from app.core.validation import (
    validate_language_tag,
    validate_password,
    validate_short_text,
    validate_username,
)
from app.domain.user_settings import UserSettingKey
from app.domain.users import User, UsernameAlreadyExists, UserNotFound
from app.services.user_service import UserService
from app.services.user_settings_service import UserSettingsService

router = APIRouter()


class UserListResponse(BaseModel):
    users: list[UserResponse]


class UserCreate(BaseModel):
    username: str
    password: str
    display_name: str
    avatar_color: str

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: str) -> str:
        return validate_username(value)

    @field_validator("password")
    @classmethod
    def _valid_password(cls, value: str) -> str:
        return validate_password(value)

    @field_validator("display_name")
    @classmethod
    def _valid_display_name(cls, value: str) -> str:
        return validate_short_text(value, "display_name", max_length=100)

    @field_validator("avatar_color")
    @classmethod
    def _valid_avatar_color(cls, value: str) -> str:
        return validate_short_text(value, "avatar_color", max_length=16)


class UserProfileUpdate(BaseModel):
    """Partial self-update — omitted fields are left unchanged, same
    convention `SettingsUpdate`/`ReminderUpdate` already use."""

    display_name: str | None = None
    avatar_color: str | None = None
    password: str | None = None

    @field_validator("display_name")
    @classmethod
    def _valid_display_name(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "display_name", max_length=100)
            if value is not None
            else None
        )

    @field_validator("avatar_color")
    @classmethod
    def _valid_avatar_color(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "avatar_color", max_length=16) if value is not None else None
        )

    @field_validator("password")
    @classmethod
    def _valid_password(cls, value: str | None) -> str | None:
        return validate_password(value) if value is not None else None


class UserSettingsUpdate(BaseModel):
    """Each field's `None` is ambiguous on its own (`SettingsUpdate`'s
    usual "omitted = unchanged" convention doesn't fit here — every
    override is clearable, unlike most household-wide settings), so
    `model_fields_set` disambiguates "omitted" from "explicitly sent as
    null" per field, same technique `SettingsUpdate`'s own
    `google_calendar_ics_url` established (see
    app/api/v1/endpoints/settings.py's module docstring)."""

    theme: Theme | None = None
    tts_voice: str | None = None
    default_language: str | None = None

    @field_validator("tts_voice")
    @classmethod
    def _valid_tts_voice(cls, value: str | None) -> str | None:
        return validate_short_text(value, "tts_voice") if value is not None else None

    @field_validator("default_language")
    @classmethod
    def _valid_default_language(cls, value: str | None) -> str | None:
        return validate_language_tag(value, "default_language") if value is not None else None


def _theme_from_body(body: UserSettingsUpdate) -> tuple[Theme | None, bool]:
    return body.theme, "theme" in body.model_fields_set


def _tts_voice_from_body(body: UserSettingsUpdate) -> tuple[str | None, bool]:
    return body.tts_voice, "tts_voice" in body.model_fields_set


def _default_language_from_body(body: UserSettingsUpdate) -> tuple[str | None, bool]:
    return body.default_language, "default_language" in body.model_fields_set


@router.get("/users", response_model=UserListResponse)
def list_users(service: UserService = Depends(get_user_service)) -> UserListResponse:
    return UserListResponse(users=[to_user_response(u) for u in service.list_users()])


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user_endpoint(
    body: UserCreate,
    current_user: User | None = Depends(get_current_user_optional),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    # Open bootstrap when no profile exists yet (someone has to be able
    # to create the first one without already being logged in); once at
    # least one exists, adding another requires an existing session —
    # any authenticated household member, not just the profile being
    # created (this app has no per-user "invite" flow, see this module's
    # own docstring).
    if service.has_any_users() and current_user is None:
        raise HTTPException(
            status_code=401, detail="A user session is required to add another profile"
        )
    try:
        user = service.create_user(
            username=body.username,
            password=body.password,
            display_name=body.display_name,
            avatar_color=body.avatar_color,
        )
    except UsernameAlreadyExists as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return to_user_response(user)


@router.get("/users/me", response_model=UserResponse)
def get_current_user_endpoint(current_user: User = Depends(require_user_session)) -> UserResponse:
    return to_user_response(current_user)


@router.patch("/users/me", response_model=UserResponse)
def update_current_user_endpoint(
    body: UserProfileUpdate,
    current_user: User = Depends(require_user_session),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    try:
        user = service.update_profile(
            current_user.id,
            display_name=body.display_name,
            avatar_color=body.avatar_color,
            password=body.password,
        )
    except UserNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return to_user_response(user)


@router.delete("/users/me", status_code=204, response_model=None)
def delete_current_user_endpoint(
    current_user: User = Depends(require_user_session),
    service: UserService = Depends(get_user_service),
) -> None:
    try:
        service.delete_user(current_user.id)
    except UserNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class UserSettingsResponse(BaseModel):
    """The caller's own *raw, unmerged* overrides — `None` means "no
    override set, using the household default", distinct from an
    override that happens to equal the household default (which
    `GET /api/v1/settings`'s merged view alone can't tell apart). Powers
    the profile-editing UI's own "use household default" vs. "override
    set to X" distinction; the merged, effective value for actually
    rendering the app (theme colors, TTS voice, language) still comes
    from `GET /api/v1/settings`, not this endpoint."""

    theme: Theme | None
    tts_voice: str | None
    default_language: str | None


@router.get("/users/me/settings", response_model=UserSettingsResponse)
def get_current_user_settings_endpoint(
    current_user: User = Depends(require_user_session),
    service: UserSettingsService = Depends(get_user_settings_service),
) -> UserSettingsResponse:
    overrides = service.get_overrides(current_user.id)
    theme_override = overrides.get(UserSettingKey.THEME)
    return UserSettingsResponse(
        theme=Theme(theme_override) if theme_override is not None else None,
        tts_voice=overrides.get(UserSettingKey.TTS_VOICE),
        default_language=overrides.get(UserSettingKey.DEFAULT_LANGUAGE),
    )


@router.put("/users/me/settings", status_code=204, response_model=None)
def update_current_user_settings_endpoint(
    body: UserSettingsUpdate,
    current_user: User = Depends(require_user_session),
    service: UserSettingsService = Depends(get_user_settings_service),
) -> None:
    """Sets or clears the caller's own personal overrides — the merged
    result is read back via `GET /api/v1/settings` (which transparently
    overlays them when a user session is present); the *raw* overrides
    (this endpoint's own `GET` counterpart above) are what the
    profile-editing UI reads to know what to show as currently set.
    See app/services/user_settings_service.py's own docstring."""
    theme, theme_provided = _theme_from_body(body)
    if theme_provided:
        if theme is None:
            service.clear_theme_override(current_user.id)
        else:
            service.set_theme_override(current_user.id, theme)

    tts_voice, tts_voice_provided = _tts_voice_from_body(body)
    if tts_voice_provided:
        if tts_voice is None:
            service.clear_tts_voice_override(current_user.id)
        else:
            service.set_tts_voice_override(current_user.id, tts_voice)

    default_language, default_language_provided = _default_language_from_body(body)
    if default_language_provided:
        if default_language is None:
            service.clear_default_language_override(current_user.id)
        else:
            service.set_default_language_override(current_user.id, default_language)
