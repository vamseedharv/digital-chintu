"""Plugin discovery, contract, and registration — the extension point for
optional features that add their own API surface without editing
api/v1/router.py directly. See docs/architecture/05_PLUGIN_SDK.md."""

import importlib.metadata
import importlib.util
import logging
import re
import sys
from abc import ABC
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.domain.intent import IntentHandler
from app.domain.secrets import Encryptor

logger = logging.getLogger(__name__)

_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_CORE_PACKAGE = "digital-chintu-backend"


class PluginMetadata(BaseModel):
    slug: str
    name: str
    version: str
    min_core_version: str

    @field_validator("slug")
    @classmethod
    def _slug_is_url_safe(cls, value: str) -> str:
        if not _SLUG_RE.fullmatch(value):
            raise ValueError(
                "slug must be lowercase alphanumeric with hyphens, e.g. 'home-assistant'"
            )
        return value


class Plugin(ABC):
    """Base class for a plugin. `metadata` is required; everything else is
    optional and defaults to a no-op, so a minimal plugin only needs
    metadata and (usually) a router."""

    metadata: PluginMetadata

    def router(self) -> APIRouter | None:
        return None

    async def on_startup(self) -> None:
        return None

    async def on_shutdown(self) -> None:
        return None

    def register_intents(
        self,
        register_intent: Callable[[IntentHandler], None],
        *,
        make_db_session: Callable[[], AbstractContextManager[Session]],
        get_secret_encryptor: Callable[[], Encryptor | None],
    ) -> None:
        """Optional. Called once during app startup (`create_app()`, not
        `on_startup()` — see below) for a plugin wanting to contribute
        `015_Intent_Router` handlers. `042_Device_Control` is the first
        plugin to implement this — see
        docs/architecture/05_PLUGIN_SDK.md's "Learnings from
        042_Device_Control" for the full reasoning.

        `register_intent` is typically `IntentRouterService.register`
        itself, passed as a plain callable rather than the service
        instance so this module never needs to import the service layer
        (`app.core` is cross-cutting infrastructure — see
        `docs/architecture/05_PLUGIN_SDK.md`'s layering note — and
        doesn't import upward from `app.services`), the same pattern
        `app/services/builtin_intents.py`'s own `register_builtin_intents`
        already uses for `get_app_name`/`get_search_service`/
        `add_shopping_item`.

        `make_db_session`/`get_secret_encryptor` exist because intent
        routing can be triggered outside any HTTP request (the voice
        pipeline's event bus, not just `POST /api/v1/intent/route` — see
        `015`'s own doc), so a plugin's handler can't rely on FastAPI's
        `Depends`-based per-request resolution its own router uses.
        `make_db_session` mirrors `app/main.py`'s own
        `_make_db_session_factory` — resolves whatever `get_db`
        dependency is currently installed, fresh per call.
        `get_secret_encryptor` resolves `app.state.secret_encryptor`
        fresh per call, the same "read `app.state` at call time, not
        registration time" shape `_make_search_service_resolver` already
        established. Both are generic core primitives, not specific to
        any one plugin — reusable by any future plugin needing Settings/
        Secrets access from an intent handler."""
        return None


class PluginLoadError(Exception):
    """A deployment-configuration error (e.g. duplicate slugs) that should
    stop the app from starting, as opposed to a single plugin failing to
    load, which is logged and skipped instead."""


@dataclass(frozen=True)
class DiscoveredPlugin:
    plugin: Plugin
    enabled: bool
    source: Path


def _parse_version(raw: str) -> tuple[int, ...]:
    """Lenient major.minor.patch parse — good enough for a floor comparison
    without pulling in a semver dependency (see Coding_Standards.md's "don't
    add abstractions until needed"). Non-numeric segments parse as 0."""
    parts = []
    for segment in raw.split(".")[:3]:
        digits = "".join(ch for ch in segment if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _core_version() -> str:
    return importlib.metadata.version(_CORE_PACKAGE)


def plugin_package_name(dir_name: str) -> str:
    """The mangled, collision-safe package name a plugin directory named
    `dir_name` is loaded under — exposed (not just internal) so a
    plugin's own test suite can import its sibling modules the same way
    the app itself does; see `import_plugin_submodule` below."""
    return f"_digital_chintu_plugin_{dir_name}"


def _ensure_plugin_namespace_package(dir_name: str, plugin_dir: Path) -> str:
    """Registers `plugin_dir` as a namespace package in `sys.modules`
    under `plugin_package_name(dir_name)`, reusing the existing module
    object if one is already registered — but always (re)pointing its
    search path at *this* `plugin_dir`, never trusting a previous call's
    value. `dir_name` alone isn't a reliable cache key across independent
    call sites: this app's own test suite reuses generic directory names
    (e.g. `"example-plugin"`) across different `tmp_path` fixtures, and a
    stale search path would make a plugin's relative sibling imports
    silently resolve against a *different* — possibly already
    torn-down — directory than the one actually being loaded. Factored
    out of `_load_plugin_module` so `import_plugin_submodule`
    (test-facing) can reuse the exact same package identity `plugin.py`
    itself loads under, rather than a second, parallel one."""
    package_name = plugin_package_name(dir_name)
    package_module = sys.modules.get(package_name)
    if package_module is None:
        package_spec = importlib.util.spec_from_loader(package_name, loader=None, is_package=True)
        if package_spec is None:
            raise ImportError(f"could not create a package spec for {plugin_dir}")
        package_module = importlib.util.module_from_spec(package_spec)
        sys.modules[package_name] = package_module
    package_module.__path__ = [str(plugin_dir)]
    return package_name


def import_plugin_submodule(plugin_dir: Path, submodule_name: str) -> ModuleType:
    """Imports `<plugin_dir>/<submodule_name>.py` as a submodule of that
    plugin's own namespace package, so its relative imports (e.g.
    `from .domain import X`) resolve exactly as they would when the app
    itself discovers and loads the plugin — the seam a plugin's own unit
    tests need to import `service.py`/`provider.py`/etc. directly
    (rather than only exercising them indirectly through a mounted
    router, which integration tests already cover). `041_Home_Assistant`
    is the first plugin to need this; see
    docs/architecture/05_PLUGIN_SDK.md's "Learnings from
    041_Home_Assistant"."""
    package_name = _ensure_plugin_namespace_package(plugin_dir.name, plugin_dir)
    module_name = f"{package_name}.{submodule_name}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    submodule_file = plugin_dir / f"{submodule_name}.py"
    spec = importlib.util.spec_from_file_location(module_name, submodule_file)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load a module spec for {submodule_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        del sys.modules[module_name]
        raise
    return module


def _load_plugin_module(dir_name: str, plugin_file: Path) -> Plugin | None:
    """Loads `plugin_file` as `<package>.plugin`, where `<package>` is a
    per-plugin namespace package rooted at the plugin's own directory —
    not a bare top-level module, as an earlier version of this function
    did. `041_Home_Assistant` (the first plugin needing more than one
    file) surfaced why that mattered: a bare top-level `plugin.py` has no
    package context, so it can't `from .domain import X` to reach a
    sibling module, and the naive fix (adding the plugin's directory to
    `sys.path` so plain `import domain` resolves) would let two plugins
    that each happen to have their own `domain.py` silently collide in
    `sys.modules["domain"]` — whichever loaded first would "win" for
    both. A per-plugin namespace package (`submodule_search_locations`
    scoped to just that plugin's directory, named after the same
    collision-safe `plugin_package_name(dir_name)` prefix
    `import_plugin_submodule` above also uses) gives every plugin its
    own isolated import namespace, so `plugin.py` and any sibling module
    use ordinary relative imports (`from .domain import X`) exactly like
    a normal Python package, without the app ever needing an
    `__init__.py` on disk. See docs/architecture/05_PLUGIN_SDK.md's
    "Learnings from 041_Home_Assistant"."""
    package_name = _ensure_plugin_namespace_package(dir_name, plugin_file.parent)
    module_name = f"{package_name}.plugin"
    try:
        spec = importlib.util.spec_from_file_location(module_name, plugin_file)
        if spec is None or spec.loader is None:
            raise ImportError(f"could not load a module spec for {plugin_file}")
        module = importlib.util.module_from_spec(spec)
        # Registered before exec so the plugin's own module-level code (and
        # anything inspecting sys.modules afterward) sees a normal import,
        # not a detached module object.
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            del sys.modules[module_name]
            raise
        plugin = getattr(module, "plugin", None)
        if not isinstance(plugin, Plugin):
            raise TypeError(f"{plugin_file} must define a module-level 'plugin: Plugin' instance")
    except Exception:
        logger.exception("Failed to load plugin from %s — skipping it", plugin_file)
        return None
    return plugin


def discover_plugins(
    plugins_dir: Path, enabled_plugins: set[str] | None = None
) -> list[DiscoveredPlugin]:
    """Scan `plugins_dir` for `<name>/plugin.py` modules exposing a
    module-level `plugin: Plugin` instance.

    A duplicate slug across two discovered plugins raises `PluginLoadError`
    (deployment misconfiguration — the app should fail to start). A single
    plugin failing to import is logged and skipped. A plugin whose
    `min_core_version` exceeds the running core, or whose slug isn't in
    `enabled_plugins` (when that allow-list is non-`None`), is still
    returned but marked `enabled=False` — see
    docs/architecture/05_PLUGIN_SDK.md's "Enabling / disabling".
    """
    if not plugins_dir.is_dir():
        return []

    core_version = _parse_version(_core_version())
    discovered: list[DiscoveredPlugin] = []
    seen_slugs: dict[str, Path] = {}

    for entry in sorted(plugins_dir.iterdir()):
        if not entry.is_dir():
            continue
        plugin_file = entry / "plugin.py"
        if not plugin_file.is_file():
            continue

        plugin = _load_plugin_module(entry.name, plugin_file)
        if plugin is None:
            continue

        slug = plugin.metadata.slug
        if slug in seen_slugs:
            raise PluginLoadError(
                f"duplicate plugin slug '{slug}' ({seen_slugs[slug]} and {entry})"
            )
        seen_slugs[slug] = entry

        version_compatible = _parse_version(plugin.metadata.min_core_version) <= core_version
        if not version_compatible:
            logger.warning(
                "Plugin '%s' requires core >= %s, running %s — discovered but disabled",
                slug,
                plugin.metadata.min_core_version,
                _core_version(),
            )

        allow_listed = enabled_plugins is None or slug in enabled_plugins
        if not allow_listed:
            logger.info("Plugin '%s' is not in ENABLED_PLUGINS — discovered but disabled", slug)

        discovered.append(
            DiscoveredPlugin(
                plugin=plugin, enabled=version_compatible and allow_listed, source=entry
            )
        )

    return discovered


def register_plugins(app: FastAPI, discovered: list[DiscoveredPlugin], api_prefix: str) -> None:
    """Store `discovered` on `app.state.plugins` (all of it, enabled or not —
    used by `GET /api/v1/plugins` and the lifespan hooks) and mount each
    *enabled* plugin's router, if it has one, at
    `{api_prefix}/plugins/{slug}`."""
    app.state.plugins = discovered
    for item in discovered:
        if not item.enabled:
            continue
        router = item.plugin.router()
        if router is not None:
            app.include_router(
                router,
                prefix=f"{api_prefix}/plugins/{item.plugin.metadata.slug}",
                tags=[item.plugin.metadata.slug],
            )
