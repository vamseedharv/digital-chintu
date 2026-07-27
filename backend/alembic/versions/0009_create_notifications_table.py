"""create notifications table

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-27

The ninth table in the app — the real, persisted in-app notification
center history `017_Reminders`/`018_Alarms` originally stubbed a
delivery interface for (see docs/features/029_Notifications.md).
Surrogate integer primary key, same convention every table since
`reminders` (0003) has used. No `updated_at`: a notification record is
created once and only ever marked read or deleted, never edited.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="system"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("notifications")
