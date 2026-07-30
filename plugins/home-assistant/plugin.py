"""Home Assistant plugin (041_Home_Assistant, extended by
042_Device_Control) — the first real plugin built against the extension
point `010_Plugin_Framework` defined (see
docs/architecture/05_PLUGIN_SDK.md). Integrates a self-hosted Home
Assistant instance's REST API: list entities/states, call a service
(e.g. turn a light on/off), plus (042) voice control via
015_Intent_Router — "turn on/off <device>" and "turn on/off the lights".
Config lives in this app's existing Settings (`homeassistant_base_url`)
and Secrets (a long-lived access token) mechanisms — see router.py's own
docstring — not a bespoke plugin-config system, since 010 never defined
one (see the SDK doc's "Learnings from 041_Home_Assistant" for why
that's fine at today's scale).

042_Device_Control deliberately extends this same plugin rather than
adding a second one — 010's SDK has no plugin-to-plugin dependency
mechanism (an explicit Non-goal), and a separate "device control" plugin
would either duplicate this one's Settings/Secrets config or depend on
it, neither of which is supported. See docs/features/042_Device_Control.md's
own "Architecture decision".

Optional/disableable by design: with no `homeassistant_base_url`
configured (the default), every route here reports "unavailable"
(`GET /status`) or fails soft (`503`), and every intent handler responds
with the same "isn't configured" message instead of erroring — the app
works fully without Home Assistant, the same fail-soft posture every
other optional integration in this app already established (Weather,
Spotify, YouTube, Search, Calendar, File Manager).

Mounted at /api/v1/plugins/home-assistant when PLUGINS_DIR includes
this directory (the repo-root plugins/ by default) and it isn't
excluded by ENABLED_PLUGINS.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.core.plugins import Plugin, PluginMetadata
from app.domain.intent import IntentHandler
from app.domain.secrets import Encryptor

from .intents import register_home_assistant_intents
from .router import get_home_assistant_service as _get_home_assistant_service
from .router import router as home_assistant_router

_home_assistant_router: APIRouter = home_assistant_router


class HomeAssistantPlugin(Plugin):
    metadata = PluginMetadata(
        slug="home-assistant",
        name="Home Assistant",
        version="0.1.0",
        min_core_version="0.2.0",
    )

    def router(self) -> APIRouter | None:
        return _home_assistant_router

    def register_intents(
        self,
        register_intent: Callable[[IntentHandler], None],
        *,
        make_db_session: Callable[[], AbstractContextManager[Session]],
        get_secret_encryptor: Callable[[], Encryptor | None],
    ) -> None:
        register_home_assistant_intents(
            register_intent,
            get_service=_get_home_assistant_service,
            make_db_session=make_db_session,
            get_secret_encryptor=get_secret_encryptor,
        )


plugin = HomeAssistantPlugin()
