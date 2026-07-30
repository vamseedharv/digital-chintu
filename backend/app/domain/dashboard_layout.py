"""Domain-level concepts for the dashboard's user-configurable widget
layout (030_Dynamic_UI) — framework-independent, no SQLAlchemy/Pydantic
coupling. Persisted via 008_Settings' existing generic key/value
mechanism (a JSON-encoded string under `SettingKey.DASHBOARD_LAYOUT`),
not a new storage mechanism or table — see
docs/features/030_Dynamic_UI.md.
"""

import json
from dataclasses import dataclass

# The dashboard's widget set, in the original fixed order 007_Dashboard/
# every widget feature since has hardcoded into DashboardPage.tsx — this
# becomes both the default order and the source of truth for "which
# widget ids exist" now that layout is user-configurable. The Photo Frame
# panel is deliberately excluded — it's a side panel with its own
# existing `photo_frame_enabled` toggle (008_Settings/023...), not a grid
# tile, so it stays out of this feature's scope (see "Non-goals" in the
# feature doc). "files" was appended by 035_File_Manager — the same
# forward-compatible reconciliation `parse_dashboard_layout` already does
# for any *future* addition to this tuple is exactly what made adding a
# widget id after this feature had already shipped a no-migration change.
# "home_assistant" was appended by 041_Home_Assistant — the first widget
# id contributed by a plugin rather than a core feature; the plugin's own
# frontend widget calls its namespaced REST API
# (/api/v1/plugins/home-assistant/...) directly, same as every other
# widget here calls its own core endpoint — see
# docs/architecture/05_PLUGIN_SDK.md's "Learnings from 041_Home_Assistant"
# for why this stays a hand-registered id rather than a dynamic,
# plugin-declared extension point.
DASHBOARD_WIDGET_IDS: tuple[str, ...] = (
    "health",
    "search",
    "weather",
    "reminders",
    "alarms",
    "todo",
    "shopping",
    "notes",
    "calendar",
    "news",
    "spotify",
    "youtube",
    "now_playing",
    "quick_actions",
    "files",
    "home_assistant",
)

_KNOWN_WIDGET_IDS = frozenset(DASHBOARD_WIDGET_IDS)


@dataclass(frozen=True)
class DashboardWidgetLayoutItem:
    """One widget's position (via its place in the containing list) and
    visibility. `widget_id` is a fixed, known identifier (see
    `DASHBOARD_WIDGET_IDS`), not a free-text/user-chosen string."""

    widget_id: str
    visible: bool


def default_dashboard_layout() -> list[DashboardWidgetLayoutItem]:
    """Every known widget, in its original fixed order, all visible —
    what a user who has never touched layout settings sees, and what an
    unreadable/corrupt stored value falls back to."""
    return [DashboardWidgetLayoutItem(widget_id=w, visible=True) for w in DASHBOARD_WIDGET_IDS]


def validate_dashboard_layout(
    items: list[DashboardWidgetLayoutItem],
) -> list[DashboardWidgetLayoutItem]:
    """Rejects an unknown widget id or a duplicate — the only two ways a
    submitted layout can be structurally invalid. Deliberately does
    *not* require every known widget id to be present: a layout that
    only mentions a subset is completed with any missing ids appended as
    visible by `parse_dashboard_layout` below on the next read — the
    same forward-compatible reconciliation a newly-added widget (one a
    future feature adds after a user already saved a layout) also relies
    on, so there's only one place ("fill in what's missing") that logic
    needs to live.
    """
    seen: set[str] = set()
    for item in items:
        if item.widget_id not in _KNOWN_WIDGET_IDS:
            raise ValueError(f"Unknown dashboard widget id: {item.widget_id!r}")
        if item.widget_id in seen:
            raise ValueError(f"Duplicate dashboard widget id: {item.widget_id!r}")
        seen.add(item.widget_id)
    return items


def parse_dashboard_layout(raw: str | None) -> list[DashboardWidgetLayoutItem]:
    """Reconstructs a layout from its stored JSON form
    (`[{"id": "...", "visible": true}, ...]`), fail-soft: `None`, invalid
    JSON, a non-list value, or entries that don't parse as expected all
    degrade gracefully rather than raising — a corrupt or hand-edited
    settings row must never break `GET /api/v1/settings` for the rest of
    the app. Also forward-compatible: any known widget id missing from
    the stored value (e.g. a widget a future feature adds, saved before
    that feature existed) is appended at the end, visible by default, so
    a user's saved layout never silently hides a widget they never had
    the chance to see."""
    parsed = _parse_json_list(raw)

    items: list[DashboardWidgetLayoutItem] = []
    seen: set[str] = set()
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        widget_id = entry.get("id")
        if not isinstance(widget_id, str) or widget_id not in _KNOWN_WIDGET_IDS:
            continue
        if widget_id in seen:
            continue
        seen.add(widget_id)
        items.append(
            DashboardWidgetLayoutItem(
                widget_id=widget_id, visible=bool(entry.get("visible", True))
            )
        )

    for widget_id in DASHBOARD_WIDGET_IDS:
        if widget_id not in seen:
            items.append(DashboardWidgetLayoutItem(widget_id=widget_id, visible=True))

    return items


def _parse_json_list(raw: str | None) -> list[object]:
    if raw is None:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def serialize_dashboard_layout(items: list[DashboardWidgetLayoutItem]) -> str:
    return json.dumps([{"id": item.widget_id, "visible": item.visible} for item in items])
