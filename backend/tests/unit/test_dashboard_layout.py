import pytest

from app.domain.dashboard_layout import (
    DASHBOARD_WIDGET_IDS,
    DashboardWidgetLayoutItem,
    default_dashboard_layout,
    parse_dashboard_layout,
    serialize_dashboard_layout,
    validate_dashboard_layout,
)


def test_default_dashboard_layout_includes_every_known_widget_visible_in_order() -> None:
    layout = default_dashboard_layout()

    assert [item.widget_id for item in layout] == list(DASHBOARD_WIDGET_IDS)
    assert all(item.visible for item in layout)


class TestValidateDashboardLayout:
    def test_accepts_a_full_valid_layout(self) -> None:
        items = [
            DashboardWidgetLayoutItem(widget_id=w, visible=True) for w in DASHBOARD_WIDGET_IDS
        ]

        assert validate_dashboard_layout(items) == items

    def test_accepts_a_partial_layout(self) -> None:
        items = [DashboardWidgetLayoutItem(widget_id="reminders", visible=False)]

        assert validate_dashboard_layout(items) == items

    def test_rejects_an_unknown_widget_id(self) -> None:
        items = [DashboardWidgetLayoutItem(widget_id="not-a-real-widget", visible=True)]

        with pytest.raises(ValueError, match="Unknown dashboard widget id"):
            validate_dashboard_layout(items)

    def test_rejects_a_duplicate_widget_id(self) -> None:
        items = [
            DashboardWidgetLayoutItem(widget_id="reminders", visible=True),
            DashboardWidgetLayoutItem(widget_id="reminders", visible=False),
        ]

        with pytest.raises(ValueError, match="Duplicate dashboard widget id"):
            validate_dashboard_layout(items)

    def test_an_empty_layout_is_valid(self) -> None:
        assert validate_dashboard_layout([]) == []


class TestParseDashboardLayout:
    def test_none_falls_back_to_the_default_layout(self) -> None:
        assert parse_dashboard_layout(None) == default_dashboard_layout()

    def test_malformed_json_falls_back_to_the_default_layout(self) -> None:
        assert parse_dashboard_layout("not json") == default_dashboard_layout()

    def test_a_json_object_instead_of_a_list_falls_back_to_the_default_layout(self) -> None:
        assert parse_dashboard_layout('{"id": "reminders", "visible": true}') == (
            default_dashboard_layout()
        )

    def test_round_trips_a_full_stored_layout(self) -> None:
        stored = '[{"id": "reminders", "visible": false}, {"id": "weather", "visible": true}]'

        parsed = parse_dashboard_layout(stored)

        assert parsed[0] == DashboardWidgetLayoutItem(widget_id="reminders", visible=False)
        assert parsed[1] == DashboardWidgetLayoutItem(widget_id="weather", visible=True)

    def test_appends_missing_known_widgets_as_visible(self) -> None:
        stored = '[{"id": "reminders", "visible": false}]'

        parsed = parse_dashboard_layout(stored)

        assert {item.widget_id for item in parsed} == set(DASHBOARD_WIDGET_IDS)
        reminders = next(item for item in parsed if item.widget_id == "reminders")
        assert reminders.visible is False
        others = [item for item in parsed if item.widget_id != "reminders"]
        assert all(item.visible for item in others)

    def test_drops_an_unknown_widget_id_from_a_stored_layout(self) -> None:
        stored = '[{"id": "not-a-real-widget", "visible": true}]'

        parsed = parse_dashboard_layout(stored)

        assert "not-a-real-widget" not in {item.widget_id for item in parsed}
        assert {item.widget_id for item in parsed} == set(DASHBOARD_WIDGET_IDS)

    def test_drops_a_duplicate_widget_id_keeping_the_first_occurrence(self) -> None:
        stored = '[{"id": "reminders", "visible": false}, {"id": "reminders", "visible": true}]'

        parsed = parse_dashboard_layout(stored)

        reminders = [item for item in parsed if item.widget_id == "reminders"]
        assert len(reminders) == 1
        assert reminders[0].visible is False

    def test_ignores_a_non_object_entry_in_the_stored_list(self) -> None:
        stored = '["not-an-object", {"id": "reminders", "visible": false}]'

        parsed = parse_dashboard_layout(stored)

        reminders = next(item for item in parsed if item.widget_id == "reminders")
        assert reminders.visible is False

    def test_missing_visible_key_defaults_to_true(self) -> None:
        stored = '[{"id": "reminders"}]'

        parsed = parse_dashboard_layout(stored)

        reminders = next(item for item in parsed if item.widget_id == "reminders")
        assert reminders.visible is True


def test_serialize_dashboard_layout_round_trips_through_parse() -> None:
    items = [
        DashboardWidgetLayoutItem(widget_id="weather", visible=False),
        DashboardWidgetLayoutItem(widget_id="reminders", visible=True),
    ]

    raw = serialize_dashboard_layout(items)
    parsed = parse_dashboard_layout(raw)

    assert parsed[0] == items[0]
    assert parsed[1] == items[1]
