"""SQLAlchemy ORM models. Persistence-technology-specific — pure domain
concepts live in app/domain instead (see docs/architecture/03_DATABASE_DESIGN.md).
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SettingModel(Base):
    """A single overridden setting. `key` matches a `SettingKey`
    (app/domain/settings.py); `value` is plain text — the repository/service
    layer is responsible for serializing and parsing it. Generic key/value
    shape on purpose: a new setting is a new key, never a schema migration.
    """

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class ContextFactModel(Base):
    """A single durable, named fact (033_Context_Memory) — user preferences
    learned over time or recurring patterns, meant to survive a restart
    and be shared across conversations. Generic key/value shape, same
    reasoning as `SettingModel` above: a new fact is a new row, never a
    schema migration — but `key` is an arbitrary caller-chosen string, not
    a fixed enum like `SettingKey` (see app/domain/context_memory.py).
    """

    __tablename__ = "context_facts"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # Optional provenance tag (e.g. "intent:favorite_team") — who recorded
    # this fact, for auditing; never interpreted by the app itself.
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )
