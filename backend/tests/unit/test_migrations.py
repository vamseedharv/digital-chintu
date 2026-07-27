"""Exercises the actual Alembic migration files via the `alembic` CLI
against a throwaway database — everything else in this suite creates
tables via Base.metadata.create_all() for speed, which never touches
alembic/versions/ at all, so this is the only place that would catch a
broken migration."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _run_alembic(args: list[str], database_url: str) -> None:
    env = {**os.environ, "DATABASE_URL": database_url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_alembic_upgrade_creates_the_settings_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "settings" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("settings")}
    assert columns == {"key", "value", "updated_at"}
    engine.dispose()


def test_alembic_downgrade_removes_the_settings_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "base"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "settings" not in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_is_idempotent(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["upgrade", "head"], database_url)  # already at head — must be a safe no-op

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_context_facts_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "context_facts" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("context_facts")}
    assert columns == {"key", "value", "source", "created_at", "updated_at"}
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_context_facts_table(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0001"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "context_facts" not in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_reminders_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "reminders" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("reminders")}
    assert columns == {
        "id",
        "title",
        "description",
        "remind_at",
        "completed",
        "fired_at",
        "created_at",
        "updated_at",
    }
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_reminders_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0002"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "reminders" not in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_alarms_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "alarms" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("alarms")}
    assert columns == {
        "id",
        "label",
        "time_of_day",
        "days_of_week",
        "enabled",
        "last_fired_at",
        "created_at",
        "updated_at",
    }
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_alarms_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0003"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "alarms" not in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_todos_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "todos" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("todos")}
    assert columns == {
        "id",
        "title",
        "description",
        "due_at",
        "completed",
        "created_at",
        "updated_at",
    }
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_todos_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0004"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "todos" not in inspector.get_table_names()
    assert "alarms" in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_shopping_items_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "shopping_items" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("shopping_items")}
    assert columns == {"id", "name", "quantity", "completed", "created_at", "updated_at"}
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_shopping_items_table(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0005"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "shopping_items" not in inspector.get_table_names()
    assert "todos" in inspector.get_table_names()
    assert "alarms" in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_notes_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "notes" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("notes")}
    assert columns == {"id", "title", "body", "created_at", "updated_at"}
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_notes_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0006"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "notes" not in inspector.get_table_names()
    assert "shopping_items" in inspector.get_table_names()
    assert "todos" in inspector.get_table_names()
    assert "alarms" in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_secrets_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "secrets" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("secrets")}
    assert columns == {"name", "ciphertext", "created_at", "updated_at"}
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_secrets_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0007"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "secrets" not in inspector.get_table_names()
    assert "notes" in inspector.get_table_names()
    assert "shopping_items" in inspector.get_table_names()
    assert "todos" in inspector.get_table_names()
    assert "alarms" in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()


def test_alembic_upgrade_creates_the_notifications_table(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "notifications" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("notifications")}
    assert columns == {"id", "title", "body", "source", "created_at", "read_at"}
    engine.dispose()


def test_alembic_downgrade_from_head_removes_only_the_notifications_table(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    _run_alembic(["upgrade", "head"], database_url)
    _run_alembic(["downgrade", "0008"], database_url)

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "notifications" not in inspector.get_table_names()
    assert "secrets" in inspector.get_table_names()
    assert "notes" in inspector.get_table_names()
    assert "shopping_items" in inspector.get_table_names()
    assert "todos" in inspector.get_table_names()
    assert "alarms" in inspector.get_table_names()
    assert "reminders" in inspector.get_table_names()
    assert "context_facts" in inspector.get_table_names()
    assert "settings" in inspector.get_table_names()
    engine.dispose()
