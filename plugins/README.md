# plugins

Drop-in location for Digital Chintu plugins (e.g. Home Assistant
integration, custom plugins — see `docs/SDS/08_Plugins/`).

The extension point itself is implemented
([docs/features/010_Plugin_Framework.md](../docs/features/010_Plugin_Framework.md),
[docs/architecture/05_PLUGIN_SDK.md](../docs/architecture/05_PLUGIN_SDK.md)):
the backend discovers any `<name>/plugin.py` here that exposes a
module-level `plugin: Plugin` instance (`backend/app/core/plugins.py`) at
startup and mounts its routes under `/api/v1/plugins/{slug}`.

`hello-plugin/` is a trivial single-file reference plugin proving that
mechanism end-to-end. `home-assistant/` is the first real, multi-file
plugin — integrates a self-hosted Home Assistant instance's REST API
(entities/states/service calls), config via this app's existing
Settings/Secrets mechanisms, optional/disableable (the app works fully
with no Home Assistant instance configured) — see
[docs/features/041_Home_Assistant.md](../docs/features/041_Home_Assistant.md).
It also contributes two `015_Intent_Router` voice handlers ("turn
on/off <device>", "turn on/off the lights") and a dashboard "Turn off
all lights" control — see
[docs/features/042_Device_Control.md](../docs/features/042_Device_Control.md).
Building both against `010`'s contract surfaced two real gaps in the
plugin framework itself (a multi-file relative-import gap in the
loader, and no way for a plugin to reach the intent router), both fixed
there, not worked around here — see
[docs/architecture/05_PLUGIN_SDK.md](../docs/architecture/05_PLUGIN_SDK.md)'s
"Learnings from 041_Home_Assistant"/"Learnings from 042_Device_Control".
**Phase 8 (Plugin Ecosystem) is now closed** — both its features are
Done.
