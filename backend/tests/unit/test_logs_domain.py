"""Unit tests for app/domain/logs.py (043_Logging) — pure parsing/
validation logic, no filesystem or `logging` module involved."""

import pytest

from app.domain.logs import InvalidLogLevel, LogEntry, parse_log_lines, validate_log_level


class TestValidateLogLevel:
    @pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    def test_accepts_every_valid_level(self, level: str) -> None:
        assert validate_log_level(level) == level

    def test_normalizes_case_and_whitespace(self) -> None:
        assert validate_log_level(" info ") == "INFO"

    def test_rejects_unknown_level(self) -> None:
        with pytest.raises(InvalidLogLevel):
            validate_log_level("VERBOSE")

    def test_rejects_empty_string(self) -> None:
        with pytest.raises(InvalidLogLevel):
            validate_log_level("")


class TestParseLogLines:
    def test_parses_a_single_well_formed_line(self) -> None:
        content = (
            "2026-07-30 10:15:23 | INFO     | app.services.weather | [a1b2c3d4] | "
            "Fetched weather for London"
        )
        entries = parse_log_lines(content)
        assert entries == [
            LogEntry(
                timestamp="2026-07-30 10:15:23",
                level="INFO",
                logger_name="app.services.weather",
                request_id="a1b2c3d4",
                message="Fetched weather for London",
            )
        ]

    def test_parses_multiple_lines_in_file_order(self) -> None:
        content = "\n".join(
            [
                "2026-07-30 10:15:23 | INFO     | app.main | [-] | first",
                "2026-07-30 10:15:24 | ERROR    | app.main | [-] | second",
            ]
        )
        entries = parse_log_lines(content)
        assert [e.message for e in entries] == ["first", "second"]

    def test_request_id_dash_means_outside_a_request(self) -> None:
        content = "2026-07-30 10:15:23 | INFO     | app.main | [-] | Starting up"
        entries = parse_log_lines(content)
        assert entries[0].request_id == "-"

    def test_traceback_lines_are_appended_to_the_previous_entrys_message(self) -> None:
        content = "\n".join(
            [
                "2026-07-30 10:15:23 | ERROR    | app.main | [-] | Something failed",
                "Traceback (most recent call last):",
                '  File "app/main.py", line 1, in <module>',
                "ValueError: boom",
            ]
        )
        entries = parse_log_lines(content)
        assert len(entries) == 1
        assert entries[0].message == (
            "Something failed\n"
            "Traceback (most recent call last):\n"
            '  File "app/main.py", line 1, in <module>\n'
            "ValueError: boom"
        )

    def test_a_non_matching_line_before_any_entry_is_dropped_not_crashed_on(self) -> None:
        content = "garbage before anything real\n2026-07-30 10:15:23 | INFO | app.main | [-] | ok"
        entries = parse_log_lines(content)
        assert len(entries) == 1
        assert entries[0].message == "ok"

    def test_blank_lines_are_ignored(self) -> None:
        content = "\n\n2026-07-30 10:15:23 | INFO | app.main | [-] | ok\n\n"
        entries = parse_log_lines(content)
        assert len(entries) == 1

    def test_empty_content_returns_no_entries(self) -> None:
        assert parse_log_lines("") == []

    def test_tolerates_levelname_padding(self) -> None:
        # %(levelname)-8s left-justifies to 8 chars — "DEBUG" pads with
        # three trailing spaces before the next " | ".
        content = "2026-07-30 10:15:23 | DEBUG    | app.main | [-] | padded"
        entries = parse_log_lines(content)
        assert entries[0].level == "DEBUG"
