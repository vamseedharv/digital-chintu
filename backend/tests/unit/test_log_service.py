"""Unit tests for LogService (043_Logging) — exercised directly against
tmp_path-based log files, never the real LOG_DIR."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.domain.logs import InvalidLogLevel
from app.services.log_service import LogService

_LINE = "2026-07-30 10:15:{sec:02d} | {level:<8s} | app.main | [-] | message {n}"


def _write_log(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def _restore_root_logger_level() -> Iterator[None]:
    original = logging.getLogger().level
    yield
    logging.getLogger().setLevel(original)


class TestGetRecentEntries:
    def test_missing_file_returns_empty_list(self, tmp_path: Path) -> None:
        service = LogService(log_file_path=tmp_path / "does-not-exist.log")
        assert service.get_recent_entries() == []

    def test_returns_entries_newest_first(self, tmp_path: Path) -> None:
        log_path = tmp_path / "backend.log"
        _write_log(
            log_path,
            [
                _LINE.format(sec=1, level="INFO", n=1),
                _LINE.format(sec=2, level="INFO", n=2),
                _LINE.format(sec=3, level="INFO", n=3),
            ],
        )
        service = LogService(log_file_path=log_path)
        entries = service.get_recent_entries()
        assert [e.message for e in entries] == ["message 3", "message 2", "message 1"]

    def test_limit_caps_the_number_of_entries_returned(self, tmp_path: Path) -> None:
        log_path = tmp_path / "backend.log"
        _write_log(log_path, [_LINE.format(sec=i, level="INFO", n=i) for i in range(10)])
        service = LogService(log_file_path=log_path)
        entries = service.get_recent_entries(limit=3)
        assert len(entries) == 3
        # Newest first, and "newest" means the last 3 written, not the
        # first 3 — a naive entries[:limit] would get this backwards.
        assert [e.message for e in entries] == ["message 9", "message 8", "message 7"]

    def test_level_filter_only_returns_matching_entries(self, tmp_path: Path) -> None:
        log_path = tmp_path / "backend.log"
        _write_log(
            log_path,
            [
                _LINE.format(sec=1, level="INFO", n=1),
                _LINE.format(sec=2, level="ERROR", n=2),
                _LINE.format(sec=3, level="INFO", n=3),
            ],
        )
        service = LogService(log_file_path=log_path)
        entries = service.get_recent_entries(level="ERROR")
        assert [e.message for e in entries] == ["message 2"]

    def test_level_filter_normalizes_case(self, tmp_path: Path) -> None:
        log_path = tmp_path / "backend.log"
        _write_log(log_path, [_LINE.format(sec=1, level="ERROR", n=1)])
        service = LogService(log_file_path=log_path)
        entries = service.get_recent_entries(level="error")
        assert len(entries) == 1

    def test_invalid_level_filter_raises(self, tmp_path: Path) -> None:
        log_path = tmp_path / "backend.log"
        _write_log(log_path, [_LINE.format(sec=1, level="INFO", n=1)])
        service = LogService(log_file_path=log_path)
        with pytest.raises(InvalidLogLevel):
            service.get_recent_entries(level="VERBOSE")


class TestLevel:
    def test_get_level_reflects_the_root_loggers_current_level(self, tmp_path: Path) -> None:
        logging.getLogger().setLevel("WARNING")
        service = LogService(log_file_path=tmp_path / "backend.log")
        assert service.get_level() == "WARNING"

    def test_set_level_changes_the_root_logger(self, tmp_path: Path) -> None:
        service = LogService(log_file_path=tmp_path / "backend.log")
        service.set_level("DEBUG")
        assert logging.getLogger().getEffectiveLevel() == logging.DEBUG
        assert service.get_level() == "DEBUG"

    def test_set_level_normalizes_case(self, tmp_path: Path) -> None:
        service = LogService(log_file_path=tmp_path / "backend.log")
        service.set_level("error")
        assert service.get_level() == "ERROR"

    def test_set_level_rejects_invalid_level(self, tmp_path: Path) -> None:
        service = LogService(log_file_path=tmp_path / "backend.log")
        with pytest.raises(InvalidLogLevel):
            service.set_level("VERBOSE")
